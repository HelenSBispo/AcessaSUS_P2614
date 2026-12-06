"""Modo de demonstração: página com barreiras servida pelo sistema e alertas do axe em português."""

import pytest
from django.core.management import call_command
from django.urls import reverse

from apps.auditorias import verificacao
from apps.auditorias.models import VerificacaoAutomatica
from apps.projetos.models import Projeto

URL_DEMO = "http://localhost:8000/demo/pagina-com-barreiras/"


@pytest.fixture
def demo(settings):
    settings.ACESSASUS_MODO_DEMO = True
    settings.VERIFICACAO_PERMITIR_REDE_LOCAL = False


def test_pagina_demo_desligada_por_padrao_em_producao(client, db, settings):
    settings.ACESSASUS_MODO_DEMO = False
    assert client.get(reverse("pagina_demo")).status_code == 404


def test_pagina_demo_no_modo_demonstracao(client, db, demo):
    r = client.get(reverse("pagina_demo"))
    assert r.status_code == 200 and "Página de demonstração" in r.content.decode()


def test_identifica_a_pagina_demo(demo):
    assert verificacao.e_pagina_demo(URL_DEMO)
    assert verificacao.e_pagina_demo("https://acessasus.exemplo.gov.br/demo/pagina-com-barreiras/")
    assert not verificacao.e_pagina_demo("http://localhost:8000/contas/entrar/")
    assert not verificacao.e_pagina_demo("ftp://localhost/demo/pagina-com-barreiras/")


def test_fora_do_modo_demo_a_protecao_ssrf_continua(settings, monkeypatch):
    settings.ACESSASUS_MODO_DEMO = False
    settings.VERIFICACAO_PERMITIR_REDE_LOCAL = False
    monkeypatch.setattr(verificacao, "resolver", lambda *a: {"127.0.0.1"})
    assert not verificacao.e_pagina_demo(URL_DEMO)
    with pytest.raises(verificacao.UrlNaoPermitida):
        verificacao.validar_destino(URL_DEMO)


def test_validar_destino_aceita_a_demo(demo):
    assert verificacao.validar_destino(URL_DEMO) == URL_DEMO


def test_traducao_do_axe():
    regras = verificacao.traducao_axe()["rules"]
    assert regras["image-alt"]["help"] == "Imagens devem ter texto alternativo"
    assert len(regras) > 90


def test_seed_cria_projeto_de_demonstracao(db, demo):
    call_command("seed_demo", verbosity=0)
    call_command("seed_demo", verbosity=0)  # idempotente
    projeto = Projeto.objects.get(nome="Portal de demonstração (página com barreiras)")
    assert projeto.paginas.get().url == URL_DEMO


def test_seed_sem_modo_demo_nao_cria(db, settings):
    settings.ACESSASUS_MODO_DEMO = False
    call_command("seed_demo", verbosity=0)
    assert not Projeto.objects.filter(nome__startswith="Portal de demonstração").exists()


def test_verificar_pagina_demo_pela_tela(cliente_auditor, auditor, base, demo, monkeypatch):
    from apps.auditorias.servicos import iniciar_auditoria
    from apps.contas.perfis import orgao_de

    chamadas = []
    monkeypatch.setattr(verificacao, "ferramenta_disponivel", lambda: True)
    monkeypatch.setattr(verificacao, "analisar_url", lambda url: chamadas.append(url) or {"violacoes": [], "versao_axe": "4.14.1"})
    projeto = Projeto.objects.create(
        nome="Demo", esfera_orgao="SMS", url_base="http://localhost:8000", criado_por=auditor, orgao=orgao_de(auditor)
    )
    pagina = projeto.adicionar_pagina("Demo", URL_DEMO)
    aud = iniciar_auditoria(projeto, [pagina], base, auditor)
    r = cliente_auditor.post(reverse("auditorias:verificar", args=[aud.pk, pagina.pk]), follow=True)
    assert "Verificação automática concluída" in r.content.decode()
    assert chamadas == [URL_DEMO] and VerificacaoAutomatica.objects.get().situacao == "CONCLUIDA"


def test_impacto_traduzido():
    v = verificacao.simplificar({"id": "x", "impact": "serious", "tags": [], "nodes": []})
    assert v["impacto"] == "grave"
