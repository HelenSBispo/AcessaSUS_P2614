"""Infraestrutura de e-mail: backend SMTP real, diagnóstico, comando testar_email, avisos de cadastro e .env."""

import smtplib
import socket
import socketserver
import ssl
import threading

import pytest
from django.contrib.auth.models import Group
from django.core import mail
from django.core.management import CommandError, call_command
from django.urls import reverse

from apps.contas.email import SMTPBackend, diagnosticar_erro_smtp, enviar_email
from apps.contas.models import Cadastro, Orgao
from apps.contas.perfis import AUDITOR, GESTOR_TI
from config.settings import carregar_dotenv

from .conftest import SENHA

# ------------------------------------------------------------------ servidor SMTP mínimo (sem TLS)


class _SMTPFalso(socketserver.StreamRequestHandler):
    """Fala o suficiente de SMTP para o smtplib entregar uma mensagem; guarda o que recebeu."""

    def _responder(self, linha: str) -> None:
        self.wfile.write((linha + "\r\n").encode())

    def handle(self):
        self._responder("220 smtp-falso pronto")
        dados, lendo_dados = [], False
        for bruto in self.rfile:
            linha = bruto.decode("utf-8", "replace").rstrip("\r\n")
            if lendo_dados:
                if linha == ".":
                    lendo_dados = False
                    self.server.mensagens.append("\n".join(dados))
                    dados = []
                    self._responder("250 OK mensagem aceita")
                else:
                    dados.append(linha)
                continue
            comando = linha[:4].upper()
            if comando == "EHLO":
                self._responder("250-smtp-falso")
                self._responder("250 AUTH PLAIN LOGIN")
            elif comando == "AUTH":
                ok = self.server.senha_correta
                self._responder("235 autenticado" if ok else "535 5.7.8 Username and Password not accepted")
            elif comando == "DATA":
                lendo_dados = True
                self._responder("354 envie os dados")
            elif comando == "QUIT":
                self._responder("221 tchau")
                return
            else:  # HELO, MAIL, RCPT, RSET, NOOP
                self._responder("250 OK")


@pytest.fixture
def smtp_falso(settings):
    servidor = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _SMTPFalso)
    servidor.daemon_threads = True
    servidor.mensagens, servidor.senha_correta = [], True
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    settings.EMAIL_BACKEND = "apps.contas.email.SMTPBackend"
    settings.EMAIL_HOST, settings.EMAIL_PORT = "127.0.0.1", servidor.server_address[1]
    settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD = "acessasus@exemplo.org", "senha-de-app"
    settings.EMAIL_USE_TLS = settings.EMAIL_USE_SSL = False
    settings.EMAIL_TIMEOUT = 5
    yield servidor
    servidor.shutdown()
    servidor.server_close()


def test_envio_real_por_smtp(smtp_falso):
    assert enviar_email(
        assunto="Olá",
        destinatarios=["pessoa@exemplo.org"],
        template_texto="contas/email/teste.txt",
        template_html="contas/email/teste.html",
    )
    assert len(smtp_falso.mensagens) == 1
    assert "pessoa@exemplo.org" in smtp_falso.mensagens[0]


def test_recuperacao_de_senha_chega_pelo_smtp(client, auditor, smtp_falso):
    r = client.post(reverse("password_reset"), {"email": auditor.email})
    assert r.status_code == 302
    assert len(smtp_falso.mensagens) == 1
    assert "/recuperar-senha/" in smtp_falso.mensagens[0]


def test_autenticacao_recusada_devolve_false_e_comando_explica(smtp_falso):
    smtp_falso.senha_correta = False
    assert not enviar_email(assunto="x", destinatarios=["a@exemplo.org"], template_texto="contas/email/teste.txt")
    with pytest.raises(CommandError, match="senha de app"):
        call_command("testar_email", "a@exemplo.org")


def test_servidor_fora_do_ar_tem_dica(settings):
    settings.EMAIL_BACKEND = "apps.contas.email.SMTPBackend"
    with socket.socket() as s:  # porta livre e fechada
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
    settings.EMAIL_HOST, settings.EMAIL_PORT, settings.EMAIL_TIMEOUT = "127.0.0.1", porta, 2
    settings.EMAIL_USE_TLS = settings.EMAIL_USE_SSL = False
    with pytest.raises(CommandError, match="Dica"):
        call_command("testar_email", "a@exemplo.org")


# ------------------------------------------------------------------ backend, diagnóstico e comando


def test_backend_verifica_certificado_do_servidor(settings):
    settings.EMAIL_USE_TLS = True
    contexto = SMTPBackend(host="smtp.exemplo.org").ssl_context
    assert contexto.verify_mode == ssl.CERT_REQUIRED and contexto.check_hostname
    assert contexto.cert_store_stats()["x509_ca"] > 0  # cadeia do certifi carregada


@pytest.mark.parametrize(
    "erro, trecho",
    [
        (smtplib.SMTPAuthenticationError(535, b"no"), "senha de app"),
        (smtplib.SMTPServerDisconnected("x"), "TLS/SSL trocado"),
        (ssl.SSLError("wrong version number"), "porta 465"),
        (ssl.SSLCertVerificationError("x"), "Certificado"),
        (socket.gaierror("x"), "resolver o endereço"),
        (TimeoutError(), "Tempo esgotado"),
        (ConnectionRefusedError(), "Conexão recusada"),
        (smtplib.SMTPSenderRefused(550, b"no", "a@b"), "remetente"),
        (ValueError("outro"), "Erro inesperado"),
    ],
)
def test_diagnostico_de_erros_smtp(erro, trecho):
    assert trecho in diagnosticar_erro_smtp(erro)


def test_comando_testar_email_envia(db, capsys):
    call_command("testar_email", "teste@exemplo.org")
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["teste@exemplo.org"]
    assert "Mensagem de teste enviada" in capsys.readouterr().out


def test_comando_nao_mostra_a_senha(db, settings, capsys):
    settings.EMAIL_HOST_PASSWORD = "segredo-muito-secreto"
    call_command("testar_email", "teste@exemplo.org")
    assert "segredo-muito-secreto" not in capsys.readouterr().out


def test_sem_destinatario_nao_envia(db):
    assert enviar_email(assunto="x", destinatarios=[""], template_texto="contas/email/teste.txt") is False
    assert mail.outbox == []


# ------------------------------------------------------------------ avisos de cadastro (RF007)


def _dados_cadastro(**extra):
    dados = {
        "first_name": "Beatriz",
        "last_name": "Rocha",
        "email": "beatriz@exemplo.org",
        "instituicao": "SMS",
        "perfil": AUDITOR,
        "orgao": Orgao.objects.get_or_create(nome="Secretaria de Teste", defaults={"sigla": "ST"})[0].pk,
        "password1": "Cadastro@Forte2026",
        "password2": "Cadastro@Forte2026",
        "aceite": "on",
    }
    dados.update(extra)
    return dados


def test_novo_cadastro_avisa_gestores(client, gestor, django_user_model):
    inativo = django_user_model.objects.create_user(username="g2@exemplo.org", email="g2@exemplo.org", password=SENHA, is_active=False)
    inativo.groups.add(Group.objects.get(name=GESTOR_TI))
    r = client.post(reverse("contas:cadastro"), _dados_cadastro())
    assert r.status_code == 302
    assert [m.to for m in mail.outbox] == [[gestor.email]]  # gestor inativo não recebe
    assert "Beatriz Rocha" in mail.outbox[0].body
    assert "http://testserver/contas/usuarios/" in mail.outbox[0].body


def test_cadastro_continua_funcionando_se_o_email_falhar(client, gestor, monkeypatch):
    monkeypatch.setattr("django.core.mail.EmailMultiAlternatives.send", lambda *a, **k: (_ for _ in ()).throw(OSError("rede")))
    r = client.post(reverse("contas:cadastro"), _dados_cadastro())
    assert r.status_code == 302
    assert Cadastro.objects.filter(usuario__username="beatriz@exemplo.org").exists()


@pytest.fixture
def pendente(db):
    from apps.contas.servicos import solicitar_cadastro

    orgao = Orgao.objects.get_or_create(nome="Secretaria de Teste", defaults={"sigla": "ST"})[0]
    return solicitar_cadastro(
        email="beatriz@exemplo.org", senha="Cadastro@Forte2026", nome="Beatriz", sobrenome="Rocha", perfil=AUDITOR, orgao=orgao
    )


def test_aprovacao_avisa_o_solicitante(cliente_gestor, pendente):
    cliente_gestor.post(reverse("contas:analisar_cadastro", args=[pendente.pk]), {"decisao": "aprovar", "perfil": AUDITOR})
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["beatriz@exemplo.org"]
    assert "liberado" in mail.outbox[0].subject and AUDITOR in mail.outbox[0].body


def test_recusa_avisa_o_solicitante(cliente_gestor, pendente):
    cliente_gestor.post(reverse("contas:analisar_cadastro", args=[pendente.pk]), {"decisao": "recusar"})
    assert len(mail.outbox) == 1 and "não foi aprovado" in mail.outbox[0].subject


def test_falha_no_aviso_de_decisao_mostra_alerta(cliente_gestor, pendente, monkeypatch):
    monkeypatch.setattr("django.core.mail.EmailMultiAlternatives.send", lambda *a, **k: (_ for _ in ()).throw(OSError("rede")))
    r = cliente_gestor.post(reverse("contas:analisar_cadastro", args=[pendente.pk]), {"decisao": "aprovar", "perfil": AUDITOR}, follow=True)
    pendente.refresh_from_db()
    assert pendente.situacao == Cadastro.APROVADO  # a decisão vale mesmo sem e-mail
    assert "Não foi possível avisar" in r.content.decode()


# ------------------------------------------------------------------ .env


def test_carregar_dotenv(tmp_path, monkeypatch):
    arquivo = tmp_path / ".env"
    arquivo.write_text(
        '# comentário\nACESSASUS_T1=valor\nACESSASUS_T2="com aspas"\n'
        "export ACESSASUS_T3='x=y'\nACESSASUS_T4=nao-sobrescreve\nlinha invalida\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("ACESSASUS_SEM_DOTENV", raising=False)
    monkeypatch.setenv("ACESSASUS_T4", "do-ambiente")
    for chave in ("ACESSASUS_T1", "ACESSASUS_T2", "ACESSASUS_T3"):
        monkeypatch.delenv(chave, raising=False)
    carregar_dotenv(arquivo)
    import os

    assert os.environ["ACESSASUS_T1"] == "valor"
    assert os.environ["ACESSASUS_T2"] == "com aspas"
    assert os.environ["ACESSASUS_T3"] == "x=y"
    assert os.environ["ACESSASUS_T4"] == "do-ambiente"
    for chave in ("ACESSASUS_T1", "ACESSASUS_T2", "ACESSASUS_T3"):
        monkeypatch.delenv(chave)


def test_pagina_500_nao_depende_do_banco(rf):
    from apps.contas.views import erro_interno

    r = erro_interno(rf.get("/"))
    assert r.status_code == 500 and "Algo deu errado" in r.content.decode()
