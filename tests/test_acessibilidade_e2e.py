"""RNF002 — verificação automática com axe-core nas telas do produto (etapa 2 do procedimento do P1 §9.2)
e fluxos de ponta a ponta no navegador (cadastro/aprovação, prévia de severidade).

Executar: pytest -m e2e  (requer Chromium do Playwright: `playwright install chromium`).
Regras: WCAG 2.0/2.1/2.2 níveis A e AA. Critério: 0 violações.
"""

import importlib
import os

import pytest
from django.core.management import call_command
from django.urls import reverse

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]

TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
SENHA = "Demo@AcessaSUS2026"


@pytest.fixture
def dados_demo(transactional_db):
    # Testes transacionais esvaziam o banco ao final; recarrega os dados das migrações de dados.
    from django.apps import apps as registro

    for modulo in (
        "apps.contas.migrations.0001_grupos_perfis",
        "apps.normas.migrations.0002_checklist_v1",
        "apps.normas.migrations.0004_checklist_v2_wcag22",
    ):
        migracao = importlib.import_module(modulo)
        (getattr(migracao, "criar_grupos", None) or migracao.carregar)(registro, None)
    call_command("seed_demo", senha=SENHA, verbosity=0)


def _verificar(page, rotulo):
    from axe_playwright_python.sync_playwright import Axe

    resultado = Axe().run(page, options={"runOnly": {"type": "tag", "values": TAGS}})
    violacoes = resultado.response["violations"]
    detalhes = "\n".join(f"- {v['id']} ({v['impact']}): {v['help']} — {len(v['nodes'])} elemento(s)" for v in violacoes)
    assert not violacoes, f"Violações de acessibilidade em {rotulo}:\n{detalhes}"


def _entrar(page, base, email):
    page.goto(base + reverse("contas:entrar"))
    page.get_by_label("E-mail").fill(email)
    page.get_by_role("textbox", name="Senha").fill(SENHA)
    page.get_by_role("button", name="Entrar").click()
    page.wait_for_url(base + "/")


def test_telas_do_auditor(page, live_server, dados_demo):
    from apps.auditorias.models import Auditoria
    from apps.projetos.models import Projeto

    base = live_server.url
    page.goto(base + reverse("contas:entrar"))
    _verificar(page, "login")
    page.goto(base + reverse("contas:cadastro"))
    _verificar(page, "criar conta")
    page.get_by_role("button", name="Enviar cadastro").click()
    _verificar(page, "criar conta com erros")
    page.goto(base + reverse("password_reset"))
    _verificar(page, "recuperar senha")
    page.get_by_label("E-mail").fill("auditora@exemplo.org")
    page.get_by_role("button", name="Enviar link de recuperação").click()
    page.wait_for_url(base + reverse("password_reset_done"))
    _verificar(page, "link de recuperação enviado")
    page.goto(base + reverse("password_reset_confirm", args=["MQ", "token-invalido"]))
    _verificar(page, "link de recuperação inválido")
    _entrar(page, base, "auditora@exemplo.org")
    andamento = Auditoria.objects.filter(status="EM_ANDAMENTO").first()
    concluida = Auditoria.objects.filter(status="CONCLUIDA").first()
    projeto = Projeto.objects.first()
    criterio, pagina = andamento.base.criterios.first(), andamento.paginas.first()
    nc = concluida.resultados.filter(status="NAO_CONFORME").first()
    telas = {
        "editar projeto": reverse("projetos:editar", args=[projeto.pk]),
        "editar página": reverse("projetos:editar_pagina", args=[projeto.pk, projeto.paginas.first().pk]),
        "minha conta": reverse("contas:minha_conta"),
        "consulta do auditor (com captura)": reverse("relatorios:consulta", args=[concluida.pk]),
        "checklist concluído": reverse("auditorias:checklist", args=[concluida.pk]) + f"?pagina={nc.pagina_id}",
        "painel": reverse("painel"),
        "projetos": reverse("projetos:lista"),
        "novo projeto": reverse("projetos:novo"),
        "detalhe do projeto": reverse("projetos:detalhe", args=[projeto.pk]),
        "nova auditoria": reverse("auditorias:nova") + f"?projeto={projeto.pk}",
        "checklist": reverse("auditorias:checklist", args=[andamento.pk]),
        "avaliar critério": reverse("auditorias:avaliar", args=[andamento.pk, criterio.pk, pagina.pk]),
    }
    for rotulo, caminho in telas.items():
        page.goto(base + caminho)
        _verificar(page, rotulo)


@pytest.mark.parametrize("tela", ["painel", "checklist", "avaliacao", "consulta"])
def test_reflow_a_320_px(page, live_server, dados_demo, tela):
    """RNF002 — o conteúdo principal cabe na página, com rolagem local no menu."""
    from apps.auditorias.models import Auditoria

    page.set_viewport_size({"width": 320, "height": 800})
    base = live_server.url
    _entrar(page, base, "auditora@exemplo.org")
    andamento = Auditoria.objects.get(status="EM_ANDAMENTO")
    concluida = Auditoria.objects.get(status="CONCLUIDA")
    criterio, pagina = andamento.base.criterios.first(), andamento.paginas.first()
    caminhos = {
        "painel": reverse("painel"),
        "checklist": reverse("auditorias:checklist", args=[andamento.pk]),
        "avaliacao": reverse("auditorias:avaliar", args=[andamento.pk, criterio.pk, pagina.pk]),
        "consulta": reverse("relatorios:consulta", args=[concluida.pk]),
    }
    destino = base + caminhos[tela]
    resposta = page.goto(destino)
    assert resposta.ok and page.url == destino

    principal = page.get_by_role("main")
    assert principal.is_visible()
    assert principal.get_by_role("heading", level=1).is_visible()
    largura, viewport = page.evaluate("() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    assert viewport == 320
    assert largura <= viewport, f"{tela}: página com {largura} px em viewport de {viewport} px"

    assert page.locator(".menu ul").evaluate(
        """menu => {
            menu.scrollLeft = menu.scrollWidth;
            return getComputedStyle(menu).overflowX === "auto" && menu.scrollLeft > 0;
        }"""
    ), f"{tela}: o menu deve manter a rolagem interna"


def test_telas_do_gestor(page, live_server, dados_demo):
    from apps.auditorias.models import Auditoria

    base = live_server.url
    _entrar(page, base, "gestor@exemplo.org")
    concluida = Auditoria.objects.filter(status="CONCLUIDA").first()
    page.goto(base + reverse("relatorios:consulta", args=[concluida.pk]))
    _verificar(page, "não conformidades por severidade")
    for rotulo, caminho in {"painel do gestor": reverse("painel"), "usuários e cadastros": reverse("contas:usuarios")}.items():
        page.goto(base + caminho)
        _verificar(page, rotulo)


def test_relatorio_exportado_html(page, live_server, dados_demo):
    """O próprio relatório HTML entregue ao gestor também passa no axe."""
    from apps.auditorias.models import Auditoria
    from apps.relatorios.geracao import gerar_html

    page.set_content(gerar_html(Auditoria.objects.get(status="CONCLUIDA")))
    _verificar(page, "relatório HTML exportado")


def test_fluxo_cadastro_aprovacao_e_primeiro_acesso(page, live_server, dados_demo):
    base = live_server.url
    page.goto(base + reverse("contas:cadastro"))
    page.get_by_label("Nome", exact=True).fill("Davi")
    page.get_by_label("Sobrenome").fill("Teles")
    page.get_by_label("E-mail institucional").fill("davi.teles@exemplo.org")
    page.get_by_label("Órgão", exact=True).select_option(label="Secretaria Municipal de Saúde (fictícia) (SMS-EX)")
    page.get_by_label("Auditor", exact=True).check()
    page.get_by_role("textbox", name="Senha", exact=True).fill("Acessivel#2026x")
    page.get_by_role("textbox", name="Confirme a senha").fill("Acessivel#2026x")
    page.get_by_label("Declaro que não registrarei").check()
    page.get_by_role("button", name="Enviar cadastro").click()
    page.get_by_role("heading", name="Cadastro enviado").wait_for()

    _entrar(page, base, "gestor@exemplo.org")
    page.goto(base + reverse("contas:usuarios"))
    page.get_by_role("button", name="Aprovar Davi Teles").click()
    page.get_by_text("Cadastro de Davi Teles aprovado como Auditor.").wait_for()
    page.get_by_role("button", name="Sair").click()

    page.goto(base + reverse("contas:entrar"))
    page.get_by_label("E-mail").fill("davi.teles@exemplo.org")
    page.get_by_role("textbox", name="Senha").fill("Acessivel#2026x")
    page.get_by_role("button", name="Entrar").click()
    page.wait_for_url(base + "/")
    page.get_by_role("heading", name="Olá, Davi").wait_for()


def test_previa_de_severidade_no_navegador(page, live_server, dados_demo):
    from apps.auditorias.models import Auditoria

    base = live_server.url
    _entrar(page, base, "auditora@exemplo.org")
    andamento = Auditoria.objects.filter(status="EM_ANDAMENTO").first()
    criterio, pagina = andamento.base.criterios.first(), andamento.paginas.first()
    page.goto(base + reverse("auditorias:avaliar", args=[andamento.pk, criterio.pk, pagina.pk]))
    assert page.locator("#bloco-nc").is_hidden() is False  # nada escolhido: tudo visível
    page.get_by_label("Conforme", exact=True).check()
    assert page.locator("#bloco-nc").is_hidden()
    page.get_by_label("Não Conforme").check()
    page.get_by_label("Impacto no usuário").select_option("ALTO")
    page.get_by_label("Alcance da barreira").select_option("PONTUAL")
    page.locator("#previa-severidade").get_by_text("Média").wait_for()  # piso por impacto: 3 → Média
    _verificar(page, "avaliação com não conformidade aberta")


def test_fluxo_principal_somente_com_teclado(page, live_server, dados_demo):
    """Etapa 3 do procedimento (teclado), automatizada: entrar e registrar um resultado sem mouse."""
    from apps.auditorias.models import Auditoria

    base = live_server.url
    page.goto(base + reverse("contas:entrar"))
    page.get_by_label("E-mail").focus()  # campo com autofocus
    page.keyboard.press("Shift+Tab")  # antes dele, na ordem de foco, só o link de salto
    assert page.evaluate("document.activeElement.textContent.trim()") == "Pular para o conteúdo"
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.id") == "id_username"
    page.keyboard.type("auditora@exemplo.org")
    page.keyboard.press("Tab")
    page.keyboard.type(SENHA)
    page.keyboard.press("Enter")
    page.wait_for_url(base + "/")

    andamento = Auditoria.objects.filter(status="EM_ANDAMENTO").first()
    criterio, pagina = andamento.base.criterios.first(), andamento.paginas.first()
    page.goto(base + reverse("auditorias:avaliar", args=[andamento.pk, criterio.pk, pagina.pk]))
    page.get_by_label("Conforme", exact=True).focus()
    page.keyboard.press("Space")
    estilo = page.evaluate("getComputedStyle(document.activeElement.closest('label')).borderColor")
    assert estilo  # rótulo do resultado escolhido recebe destaque
    page.get_by_role("button", name="Salvar avaliação").focus()
    contorno = page.evaluate("getComputedStyle(document.activeElement).outlineStyle")
    assert contorno == "solid"  # foco visível (WCAG 2.4.7)
    page.keyboard.press("Enter")
    page.get_by_text(f"{criterio.codigo}: Conforme registrado.").wait_for()
