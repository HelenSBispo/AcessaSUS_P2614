"""RF007 / UC-07 — autocadastro, aprovação pelo Gestor de TI e gestão de perfis."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.contas.forms import MENSAGEM_PENDENTE, MENSAGEM_RECUSADO
from apps.contas.models import Cadastro, Orgao
from apps.contas.perfis import AUDITOR, GESTOR_TI, perfil_de

SENHA_NOVA = "Acessivel#2026x"


def _dados(**extra):
    dados = {
        "first_name": "Beatriz",
        "last_name": "Rocha",
        "email": "Beatriz.Rocha@Exemplo.org",
        "instituicao": "Equipe UX",
        "perfil": AUDITOR,
        "orgao": Orgao.objects.get_or_create(nome="Secretaria de Teste", defaults={"sigla": "ST"})[0].pk,
        "password1": SENHA_NOVA,
        "password2": SENHA_NOVA,
        "aceite": "on",
    }
    dados.update(extra)
    return dados


@pytest.fixture
def pendente(db):
    from django.test import Client

    Client().post(reverse("contas:cadastro"), _dados())  # cliente próprio: o do teste pode já estar logado
    return Cadastro.objects.get()


def test_cadastro_cria_conta_inativa_e_pendente(client, db):
    r = client.post(reverse("contas:cadastro"), _dados())
    assert r.status_code == 302 and r["Location"] == reverse("contas:cadastro_enviado")
    u = get_user_model().objects.get()
    assert u.username == "beatriz.rocha@exemplo.org"  # e-mail normalizado
    assert not u.is_active and u.check_password(SENHA_NOVA)
    assert u.cadastro.situacao == Cadastro.PENDENTE and u.cadastro.perfil_solicitado == AUDITOR
    assert perfil_de(u) is None  # sem perfil até a aprovação (RN05)


@pytest.mark.parametrize(
    ("alteracao", "campo"),
    [
        ({"password2": "outra-senha-123"}, "password2"),
        ({"password1": "12345678", "password2": "12345678"}, "password1"),
        ({"aceite": ""}, "aceite"),
        ({"email": "nao-e-email"}, "email"),
        ({"perfil": "Administrador"}, "perfil"),
    ],
    ids=["senhas-diferentes", "senha-fraca", "sem-aceite-lgpd", "email-invalido", "perfil-inexistente"],
)
def test_cadastro_invalido_nao_cria_usuario(client, db, alteracao, campo):
    r = client.post(reverse("contas:cadastro"), _dados(**alteracao))
    assert r.status_code == 400
    assert campo in r.context["form"].errors
    assert not get_user_model().objects.exists()


def test_email_duplicado_e_recusado(client, auditor):
    r = client.post(reverse("contas:cadastro"), _dados(email=auditor.username.upper()))
    assert r.status_code == 400 and "email" in r.context["form"].errors


def test_pendente_nao_entra_e_ve_situacao(client, pendente):
    r = client.post(reverse("contas:entrar"), {"username": "beatriz.rocha@exemplo.org", "password": SENHA_NOVA})
    assert r.status_code == 200 and MENSAGEM_PENDENTE in r.content.decode()


def test_pendente_com_senha_errada_recebe_mensagem_generica(client, pendente):
    r = client.post(reverse("contas:entrar"), {"username": "beatriz.rocha@exemplo.org", "password": "errada"})
    corpo = r.content.decode()
    assert "E-mail ou senha inválidos" in corpo and "aguarda aprovação" not in corpo  # não revela a conta


def test_gestor_aprova_com_perfil_e_usuario_entra(client, gestor, pendente):
    client.force_login(gestor)
    r = client.post(reverse("contas:analisar_cadastro", args=[pendente.pk]), {"decisao": "aprovar", "perfil": GESTOR_TI})
    assert r.status_code == 302
    pendente.refresh_from_db()
    assert pendente.situacao == Cadastro.APROVADO and pendente.analisado_por == gestor
    assert pendente.usuario.is_active and perfil_de(pendente.usuario) == GESTOR_TI  # gestor pode conceder outro perfil
    client.logout()
    r = client.post(reverse("contas:entrar"), {"username": "beatriz.rocha@exemplo.org", "password": SENHA_NOVA})
    assert r.status_code == 302


def test_gestor_recusa_e_usuario_ve_recusa(client, gestor, pendente):
    client.force_login(gestor)
    client.post(reverse("contas:analisar_cadastro", args=[pendente.pk]), {"decisao": "recusar"})
    pendente.refresh_from_db()
    assert pendente.situacao == Cadastro.RECUSADO and not pendente.usuario.is_active
    client.logout()
    r = client.post(reverse("contas:entrar"), {"username": "beatriz.rocha@exemplo.org", "password": SENHA_NOVA})
    assert MENSAGEM_RECUSADO in r.content.decode()


def test_cadastro_ja_analisado_nao_e_reanalisado(client, gestor, pendente):
    client.force_login(gestor)
    url = reverse("contas:analisar_cadastro", args=[pendente.pk])
    client.post(url, {"decisao": "recusar"})
    client.post(url, {"decisao": "aprovar", "perfil": AUDITOR})
    pendente.refresh_from_db()
    assert pendente.situacao == Cadastro.RECUSADO and not pendente.usuario.is_active


def test_aprovar_sem_perfil_nao_altera(client, gestor, pendente):
    client.force_login(gestor)
    client.post(reverse("contas:analisar_cadastro", args=[pendente.pk]), {"decisao": "aprovar", "perfil": ""})
    pendente.refresh_from_db()
    assert pendente.pendente


def test_auditor_nao_gerencia_usuarios(cliente_auditor, pendente):
    assert cliente_auditor.get(reverse("contas:usuarios")).status_code == 403
    r = cliente_auditor.post(reverse("contas:analisar_cadastro", args=[pendente.pk]), {"decisao": "aprovar", "perfil": AUDITOR})
    assert r.status_code == 403
    pendente.refresh_from_db()
    assert pendente.pendente


def test_tela_de_usuarios_lista_pendentes(cliente_gestor, pendente):
    r = cliente_gestor.get(reverse("contas:usuarios"))
    assert r.status_code == 200 and "Beatriz Rocha" in r.content.decode()
    r = cliente_gestor.get(reverse("contas:usuarios"), {"q": "beatriz"})
    assert r.context["pagina"].paginator.count == 1


def test_gestor_altera_perfil_e_desativa(cliente_gestor, auditor):
    r = cliente_gestor.post(reverse("contas:alterar_usuario", args=[auditor.pk]), {"perfil": GESTOR_TI, "ativo": ""})
    assert r.status_code == 302
    auditor.refresh_from_db()
    assert perfil_de(auditor) == GESTOR_TI and not auditor.is_active


def test_gestor_nao_se_desativa(cliente_gestor, gestor):
    r = cliente_gestor.post(reverse("contas:alterar_usuario", args=[gestor.pk]), {"perfil": GESTOR_TI, "ativo": ""})
    assert r.status_code == 400
    gestor.refresh_from_db()
    assert gestor.is_active


def test_usuario_logado_e_redirecionado_do_cadastro(cliente_auditor):
    assert cliente_auditor.get(reverse("contas:cadastro")).status_code == 302


def test_minha_conta_altera_senha(cliente_auditor, auditor):
    from tests.conftest import SENHA

    r = cliente_auditor.post(
        reverse("contas:minha_conta"), {"old_password": SENHA, "new_password1": SENHA_NOVA, "new_password2": SENHA_NOVA}
    )
    assert r.status_code == 302
    auditor.refresh_from_db()
    assert auditor.check_password(SENHA_NOVA)
    assert cliente_auditor.get(reverse("painel")).status_code == 200  # sessão mantida
