"""Testes relacionados a senha e sessoes inativas (RNF007)"""

from datetime import timedelta

from django.conf import global_settings
from django.contrib.sessions.models import Session
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from tests.conftest import SENHA


def _entra(client, usuario):
    return client.post(reverse("contas:entrar"), {"username": usuario.email, "password": SENHA})


def test_senha_armazenada_hash(django_user_model, settings):
    settings.PASSWORD_HASHERS = global_settings.PASSWORD_HASHERS

    usuario = django_user_model.objects.create_user(username="h@exemplo.org", email="h@exemplo.org", password=SENHA)

    assert SENHA not in usuario.password
    assert usuario.password.startswith("pbkdf2_sha256$")
    assert usuario.check_password(SENHA)


def test_cookie_sessao_expira_30_minutos_e_e_httponly(auditor):
    client = Client()
    _entra(client, auditor)
    cookie = client.cookies["sessionid"]
    assert cookie["max-age"] == 30 * 60
    assert cookie["httponly"]


def test_nova_requisicao_renova_a_sessao(auditor):
    client = Client()
    _entra(client, auditor)
    sessao = Session.objects.get()
    sessao.expire_date = timezone.now() + timedelta(minutes=5)
    sessao.save()
    client.get(reverse("painel"))

    sessao_renovada = Session.objects.get()
    assert sessao_renovada.expire_date > timezone.now() + timedelta(minutes=29)


def test_sessao_expirada_exige_novo_login(auditor):
    client = Client()
    _entra(client, auditor)

    assert client.get(reverse("painel")).status_code == 200

    Session.objects.update(expire_date=timezone.now() - timedelta(minutes=1))

    resposta = client.get(reverse("painel"))

    assert resposta.status_code == 302
    assert "/contas/entrar/" in resposta["Location"]
