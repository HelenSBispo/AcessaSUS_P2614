"""Versão e ambiente identificáveis na tela e no /saude/ (guia do Demo Day: identificar a versão demonstrada)."""

import tomllib
from pathlib import Path

from django.conf import settings
from django.urls import reverse

from config.settings import ler_versao

RAIZ = Path(__file__).resolve().parent.parent


def test_versao_vem_do_pyproject():
    with open(RAIZ / "pyproject.toml", "rb") as arquivo:
        esperada = tomllib.load(arquivo)["project"]["version"]
    assert ler_versao() == esperada == settings.ACESSASUS_VERSAO


def test_tela_de_entrada_mostra_versao_e_ambiente(client, db, settings):
    settings.ACESSASUS_AMBIENTE = "homologação"
    settings.ACESSASUS_MODO_DEMO = True
    html = client.get(reverse("contas:entrar")).content.decode()
    assert f"AcessaSUS v{settings.ACESSASUS_VERSAO}" in html
    assert "Ambiente: homologação" in html
    assert "Modo de demonstração (dados fictícios)" in html


def test_menu_mostra_versao_sem_aviso_de_demo_em_producao(client, auditor, settings):
    settings.ACESSASUS_AMBIENTE = "produção"
    settings.ACESSASUS_MODO_DEMO = False
    client.force_login(auditor)
    html = client.get(reverse("painel")).content.decode()
    assert f"AcessaSUS v{settings.ACESSASUS_VERSAO} · Ambiente: produção" in html
    assert "Modo de demonstração" not in html


def test_saude_informa_versao_e_ambiente(client, db):
    corpo = client.get("/saude/").json()
    assert corpo["versao"] == settings.ACESSASUS_VERSAO
    assert corpo["ambiente"] == settings.ACESSASUS_AMBIENTE
