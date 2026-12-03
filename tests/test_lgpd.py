"""LGPD: termo de uso, Minha conta (dados, e-mail), exportação e exclusão por anonimização."""

import json

import pytest
from django.contrib.auth import get_user_model
from django.core import mail, signing
from django.urls import reverse

from apps.atividades.models import RegistroAtividade
from apps.atividades.registro import registrar
from apps.contas import lgpd
from apps.contas.models import AceiteTermo

from .conftest import SENHA

# ------------------------------------------------------------------ termo de uso


@pytest.fixture
def exigir_termo(settings):
    settings.EXIGIR_ACEITE_TERMO = True


def test_termos_e_publico(client, db):
    r = client.get(reverse("termos"))
    assert r.status_code == 200 and "Seus direitos" in r.content.decode()


def test_sem_aceite_redireciona_para_o_termo(exigir_termo, cliente_auditor):
    r = cliente_auditor.get(reverse("projetos:lista"))
    assert r.status_code == 302 and r.url.startswith(reverse("contas:termo")) and "next=/projetos/" in r.url


def test_aceitar_libera_e_volta_para_a_pagina(exigir_termo, cliente_auditor, auditor, settings):
    r = cliente_auditor.post(reverse("contas:termo"), {"aceito": "1", "next": "/projetos/"})
    assert r.url == "/projetos/"
    assert AceiteTermo.objects.get(usuario=auditor).versao == settings.TERMO_VERSAO
    assert cliente_auditor.get(reverse("projetos:lista")).status_code == 200
    assert RegistroAtividade.objects.filter(acao="termo_aceito").exists()


def test_aceite_exige_marcar(exigir_termo, cliente_auditor):
    assert cliente_auditor.post(reverse("contas:termo"), {"next": "/"}).status_code == 400


def test_next_externo_e_ignorado(exigir_termo, cliente_auditor):
    r = cliente_auditor.post(reverse("contas:termo"), {"aceito": "1", "next": "https://malicioso.exemplo/"})
    assert r.url == reverse("painel")


def test_nova_versao_exige_novo_aceite(exigir_termo, cliente_auditor, auditor, settings):
    lgpd.registrar_aceite(auditor)
    assert cliente_auditor.get(reverse("painel")).status_code == 200
    settings.TERMO_VERSAO = "2027-01"
    assert cliente_auditor.get(reverse("painel")).status_code == 302


def test_cadastro_registra_aceite(client, orgao):
    from apps.contas.perfis import AUDITOR

    dados = {
        "first_name": "Ana",
        "last_name": "Lima",
        "email": "ana@exemplo.org",
        "orgao": orgao.pk,
        "perfil": AUDITOR,
        "password1": "Cadastro@Forte2026",
        "password2": "Cadastro@Forte2026",
        "aceite": "on",
    }
    client.post(reverse("contas:cadastro"), dados)
    assert AceiteTermo.objects.filter(usuario__username="ana@exemplo.org").exists()


# ------------------------------------------------------------------ minha conta


def test_alterar_nome(cliente_auditor, auditor):
    r = cliente_auditor.post(reverse("contas:minha_conta"), {"acao": "dados", "first_name": "Novo", "last_name": "Nome"})
    assert r.status_code == 302
    auditor.refresh_from_db()
    assert auditor.get_full_name() == "Novo Nome"


def test_troca_de_email_com_confirmacao(cliente_auditor, auditor, client):
    r = cliente_auditor.post(reverse("contas:minha_conta"), {"acao": "email", "novo_email": "Novo@Exemplo.org", "senha_atual": SENHA})
    assert r.status_code == 302
    auditor.refresh_from_db()
    assert auditor.email == "auditor@exemplo.org"  # só muda depois de confirmar
    assert mail.outbox[0].to == ["novo@exemplo.org"]
    link = next(p for p in mail.outbox[0].body.split() if "/contas/confirmar-email/" in p)
    r = cliente_auditor.get(link, follow=True)
    auditor.refresh_from_db()
    assert auditor.email == auditor.username == "novo@exemplo.org"
    assert mail.outbox[-1].to == ["auditor@exemplo.org"] and "foi alterado" in mail.outbox[-1].subject
    r = cliente_auditor.get(link, follow=True)  # reuso do link
    assert "não vale mais" in r.content.decode()


def test_troca_de_email_exige_senha_e_email_livre(cliente_auditor, gestor):
    r = cliente_auditor.post(reverse("contas:minha_conta"), {"acao": "email", "novo_email": "x@exemplo.org", "senha_atual": "errada"})
    assert r.status_code == 400 and "Senha incorreta" in r.content.decode()
    r = cliente_auditor.post(reverse("contas:minha_conta"), {"acao": "email", "novo_email": gestor.email, "senha_atual": SENHA})
    assert r.status_code == 400 and "Já existe uma conta" in r.content.decode()


def test_link_de_troca_adulterado_ou_expirado(client, auditor, settings):
    r = client.get(reverse("contas:confirmar_email", args=["lixo"]), follow=True)
    assert "Link inválido" in r.content.decode()
    settings.TROCA_EMAIL_VALIDADE = -1
    token = lgpd.gerar_token_troca_email(auditor, "z@exemplo.org")
    with pytest.raises(Exception, match="expirou"):
        lgpd.confirmar_troca_email(token)


def test_alterar_senha_continua_funcionando(cliente_auditor, auditor):
    r = cliente_auditor.post(
        reverse("contas:minha_conta"),
        {"acao": "senha", "old_password": SENHA, "new_password1": "Outra@Senha2026", "new_password2": "Outra@Senha2026"},
    )
    assert r.status_code == 302
    auditor.refresh_from_db()
    assert auditor.check_password("Outra@Senha2026")


# ------------------------------------------------------------------ acesso aos dados


def test_baixar_meus_dados(cliente_auditor, auditor, auditoria):
    registrar(None, "login", usuario=auditor)
    r = cliente_auditor.post(reverse("contas:meus_dados"))
    assert r["Content-Disposition"].endswith('meus-dados.json"')
    dados = json.loads(r.content)
    assert dados["conta"]["email"] == auditor.email and dados["conta"]["orgao"]
    assert dados["auditorias"][0]["papel"] == "responsável"
    assert any(a["acao"] == "Entrou no sistema" for a in dados["atividades"])


def test_meus_dados_so_por_post(cliente_auditor):
    assert cliente_auditor.get(reverse("contas:meus_dados")).status_code == 405


# ------------------------------------------------------------------ eliminação


def test_excluir_conta_anonimiza_e_preserva_auditoria(client, auditor, auditoria):
    client.post(reverse("contas:entrar"), {"username": auditor.email, "password": "errada"})
    client.force_login(auditor)
    assert client.get(reverse("contas:excluir_conta")).status_code == 200
    r = client.post(reverse("contas:excluir_conta"), {"senha_atual": SENHA, "confirmo": "on"})
    assert r.url == reverse("contas:entrar")
    u = get_user_model().objects.get(pk=auditor.pk)
    assert not u.is_active and not u.has_usable_password() and u.email == "" and u.get_full_name() == "Usuário removido"
    assert u.username == f"removido-{u.pk}@acessasus.invalid"
    auditoria.refresh_from_db()
    assert auditoria.auditor_id == u.pk  # o histórico continua
    assert not RegistroAtividade.objects.filter(usuario_rotulo__iexact="auditor@exemplo.org").exists()
    assert not RegistroAtividade.objects.filter(usuario=u, ip__isnull=False).exclude(acao="conta_excluida").exists()
    assert client.get(reverse("painel")).status_code == 302  # deslogado


def test_excluir_exige_senha_e_confirmacao(cliente_auditor, auditor):
    r = cliente_auditor.post(reverse("contas:excluir_conta"), {"senha_atual": "errada"})
    assert r.status_code == 400
    auditor.refresh_from_db()
    assert auditor.is_active


def test_unico_gestor_nao_exclui(cliente_gestor, gestor):
    r = cliente_gestor.post(reverse("contas:excluir_conta"), {"senha_atual": SENHA, "confirmo": "on"})
    assert r.status_code == 400 and "único Gestor de TI" in r.content.decode()


def test_superusuario_nao_exclui_pela_tela(db, django_user_model):
    admin = django_user_model.objects.create_superuser(username="a@exemplo.org", email="a@exemplo.org", password=SENHA)
    with pytest.raises(Exception, match="administrador"):
        lgpd.anonimizar_conta(admin)


def test_token_assinado_nao_pode_ser_forjado(auditor):
    token = signing.dumps({"u": auditor.pk, "de": auditor.email, "para": "x@y.org"}, salt="outro-sal")
    with pytest.raises(Exception, match="inválido"):
        lgpd.confirmar_troca_email(token)
