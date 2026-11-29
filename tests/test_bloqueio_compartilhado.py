"""RA-02 / DT-01 — o contador de tentativas de login fica no banco, compartilhado entre processos."""

from datetime import timedelta

from django.core.cache import cache
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.contas.models import TentativaLogin
from tests.conftest import SENHA


def _errar(cliente, usuario, vezes):
    for _ in range(vezes):
        cliente.post(reverse("contas:entrar"), {"username": usuario.username, "password": "errada"})


def test_bloqueio_vale_para_outro_processo(auditor):
    """Simula dois workers: clientes distintos e cache local zerado entre eles."""
    _errar(Client(), auditor, 3)
    cache.clear()  # outro processo não teria nada em memória local
    _errar(Client(), auditor, 2)
    cache.clear()
    r = Client().post(reverse("contas:entrar"), {"username": auditor.username, "password": SENHA})
    assert r.status_code == 200 and "bloqueado" in r.content.decode()
    assert TentativaLogin.objects.get(identificador=auditor.username).falhas == 5


def test_identificador_ignora_maiusculas_e_espacos(auditor):
    _errar(Client(), auditor, 4)
    Client().post(reverse("contas:entrar"), {"username": f"  {auditor.username.upper()} ", "password": "x"})
    assert TentativaLogin.esta_bloqueado(auditor.username)


def test_login_correto_zera_contador(client, auditor):
    _errar(client, auditor, 4)
    r = client.post(reverse("contas:entrar"), {"username": auditor.username, "password": SENHA})
    assert r.status_code == 302
    assert not TentativaLogin.objects.filter(identificador=auditor.username).exists()


def test_bloqueio_expira_apos_15_minutos(client, auditor):
    _errar(client, auditor, 5)
    TentativaLogin.objects.update(ultima_falha=timezone.now() - timedelta(minutes=16))
    r = client.post(reverse("contas:entrar"), {"username": auditor.username, "password": SENHA})
    assert r.status_code == 302


def test_falha_apos_janela_recomeca_contagem(db):
    TentativaLogin.objects.create(identificador="x@exemplo.org", falhas=4, ultima_falha=timezone.now() - timedelta(hours=1))
    assert TentativaLogin.registrar_falha("x@exemplo.org") == 1
