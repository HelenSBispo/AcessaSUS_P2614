"""Recuperação de senha por e-mail (RF006): fluxo completo, privacidade, limites e falhas de SMTP."""

import re
import smtplib

import pytest
from django.core import mail
from django.urls import reverse

from apps.contas.models import Cadastro, TentativaLogin

from .conftest import SENHA

NOVA_SENHA = "Nova@SenhaForte2026"


def _pedir(client, email, **extra):
    return client.post(reverse("password_reset"), {"email": email}, **extra)


def _link(mensagem) -> str:
    return re.search(r"https?://\S+/recuperar-senha/\S+/\S+/", mensagem.body).group(0)


def test_formulario_de_recuperacao_abre(client, db):
    r = client.get(reverse("password_reset"))
    assert r.status_code == 200
    assert "Recuperar senha" in r.content.decode()


def test_pagina_de_enviado_existe(client, db):
    """Antes da correção esta página não tinha template e o fluxo terminava em erro 500."""
    r = client.get(reverse("password_reset_done"))
    assert r.status_code == 200
    assert "Verifique seu e-mail" in r.content.decode()


def test_fluxo_completo_redefine_senha_e_permite_entrar(client, auditor):
    r = _pedir(client, auditor.email)
    assert r.status_code == 302 and r.url == reverse("password_reset_done")
    assert len(mail.outbox) == 1
    mensagem = mail.outbox[0]
    assert mensagem.to == [auditor.email]
    assert "Redefinição de senha" in mensagem.subject
    assert "\n" not in mensagem.subject
    assert mensagem.alternatives and mensagem.alternatives[0][1] == "text/html"
    assert "Cadastrar nova senha" in mensagem.alternatives[0][0]

    link = _link(mensagem)
    r = client.get(link, follow=True)  # o Django troca o token da URL por um marcador de sessão
    assert r.status_code == 200 and r.context["validlink"]
    r = client.post(r.redirect_chain[-1][0], {"new_password1": NOVA_SENHA, "new_password2": NOVA_SENHA})
    assert r.status_code == 302 and r.url == reverse("password_reset_complete")
    assert client.get(r.url).status_code == 200

    auditor.refresh_from_db()
    assert auditor.check_password(NOVA_SENHA)
    r = client.post(reverse("contas:entrar"), {"username": auditor.email, "password": NOVA_SENHA})
    assert r.status_code == 302


def test_link_so_pode_ser_usado_uma_vez(client, auditor):
    _pedir(client, auditor.email)
    link = _link(mail.outbox[0])
    r = client.get(link, follow=True)
    client.post(r.redirect_chain[-1][0], {"new_password1": NOVA_SENHA, "new_password2": NOVA_SENHA})
    r = client.get(link, follow=True)
    assert r.context["validlink"] is False
    assert "inválido ou já expirou" in r.content.decode()


def test_senha_fraca_e_recusada_na_redefinicao(client, auditor):
    _pedir(client, auditor.email)
    r = client.get(_link(mail.outbox[0]), follow=True)
    r = client.post(r.redirect_chain[-1][0], {"new_password1": "12345678", "new_password2": "12345678"})
    assert r.status_code == 200 and r.context["form"].errors
    auditor.refresh_from_db()
    assert auditor.check_password(SENHA)


def test_email_e_case_insensitive(client, auditor):
    _pedir(client, auditor.email.upper())
    assert len(mail.outbox) == 1


def test_email_desconhecido_nao_envia_e_nao_revela(client, auditor):
    r = _pedir(client, "ninguem@exemplo.org")
    assert r.status_code == 302 and r.url == reverse("password_reset_done")
    assert mail.outbox == []


def test_conta_aguardando_aprovacao_nao_recebe_link(client, django_user_model, db):
    u = django_user_model.objects.create_user(
        username="pendente@exemplo.org", email="pendente@exemplo.org", password=SENHA, is_active=False
    )
    Cadastro.objects.create(usuario=u, perfil_solicitado="Auditor")
    r = _pedir(client, u.email)
    assert r.status_code == 302 and mail.outbox == []


def test_link_usa_url_publica_quando_configurada(client, auditor, settings):
    settings.ACESSASUS_URL_PUBLICA = "https://acessasus.exemplo.gov.br"
    _pedir(client, auditor.email)
    assert _link(mail.outbox[0]).startswith("https://acessasus.exemplo.gov.br/recuperar-senha/")


def test_link_usa_host_da_requisicao_por_padrao(client, auditor):
    _pedir(client, auditor.email)
    assert _link(mail.outbox[0]).startswith("http://testserver/recuperar-senha/")


def test_limite_de_pedidos_por_email(client, auditor, settings):
    for i in range(settings.RECUPERACAO_MAX_PEDIDOS + 2):
        _pedir(client, auditor.email, REMOTE_ADDR=f"10.0.0.{i}")  # IPs diferentes: só o limite por e-mail atua
    assert len(mail.outbox) == settings.RECUPERACAO_MAX_PEDIDOS


def test_limite_de_pedidos_por_ip(client, auditor, settings):
    for i in range(settings.RECUPERACAO_MAX_PEDIDOS):
        assert _pedir(client, f"x{i}@exemplo.org").status_code == 302
    r = _pedir(client, auditor.email)
    assert r.status_code == 429
    assert "Muitas solicitações" in r.content.decode()
    assert mail.outbox == []


def test_falha_de_smtp_nao_gera_erro_500_e_registra_dica(client, auditor, monkeypatch, caplog):
    def falhar(self, *a, **k):
        raise smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted")

    monkeypatch.setattr("django.core.mail.EmailMultiAlternatives.send", falhar)
    with caplog.at_level("ERROR", logger="acessasus.email"):
        r = _pedir(client, auditor.email)
    assert r.status_code == 302 and r.url == reverse("password_reset_done")
    assert "senha de app" in caplog.text


def test_redefinir_senha_desbloqueia_login(client, auditor, settings):
    for _ in range(settings.LOGIN_MAX_TENTATIVAS):
        TentativaLogin.registrar_falha(auditor.username)
    assert TentativaLogin.esta_bloqueado(auditor.username)
    _pedir(client, auditor.email)
    r = client.get(_link(mail.outbox[0]), follow=True)
    client.post(r.redirect_chain[-1][0], {"new_password1": NOVA_SENHA, "new_password2": NOVA_SENHA})
    assert not TentativaLogin.esta_bloqueado(auditor.username)


def test_tela_de_entrar_tem_link_para_recuperar(client, db):
    assert reverse("password_reset") in client.get(reverse("contas:entrar")).content.decode()


@pytest.mark.parametrize("url", ["password_reset", "password_reset_done", "password_reset_complete"])
def test_paginas_publicas_do_fluxo(client, db, url):
    assert client.get(reverse(url)).status_code == 200


# ------------------------------------------------------------------ envio pelo Gestor de TI


def test_gestor_envia_link_de_redefinicao(cliente_gestor, auditor):
    r = cliente_gestor.post(reverse("contas:enviar_redefinicao", args=[auditor.pk]), follow=True)
    assert "Link de redefinição de senha enviado" in r.content.decode()
    assert len(mail.outbox) == 1 and mail.outbox[0].to == [auditor.email]
    link = _link(mail.outbox[0])
    from django.test import Client

    anonimo = Client()
    r = anonimo.get(link, follow=True)
    assert r.context["validlink"]
    anonimo.post(r.redirect_chain[-1][0], {"new_password1": NOVA_SENHA, "new_password2": NOVA_SENHA})
    auditor.refresh_from_db()
    assert auditor.check_password(NOVA_SENHA)


def test_gestor_ve_botao_de_redefinicao(cliente_gestor, auditor):
    r = cliente_gestor.get(reverse("contas:alterar_usuario", args=[auditor.pk]))
    assert reverse("contas:enviar_redefinicao", args=[auditor.pk]) in r.content.decode()


def test_auditor_nao_pode_enviar_link_para_outros(cliente_auditor, outro_auditor):
    r = cliente_auditor.post(reverse("contas:enviar_redefinicao", args=[outro_auditor.pk]))
    assert r.status_code == 403 and mail.outbox == []


def test_conta_inativa_nao_recebe_link_do_gestor(cliente_gestor, auditor):
    auditor.is_active = False
    auditor.save()
    r = cliente_gestor.post(reverse("contas:enviar_redefinicao", args=[auditor.pk]), follow=True)
    assert "Só contas ativas" in r.content.decode() and mail.outbox == []


def test_falha_no_envio_pelo_gestor_mostra_erro(cliente_gestor, auditor, monkeypatch):
    monkeypatch.setattr("django.core.mail.EmailMultiAlternatives.send", lambda *a, **k: (_ for _ in ()).throw(OSError("rede")))
    r = cliente_gestor.post(reverse("contas:enviar_redefinicao", args=[auditor.pk]), follow=True)
    assert "testar_email" in r.content.decode()
