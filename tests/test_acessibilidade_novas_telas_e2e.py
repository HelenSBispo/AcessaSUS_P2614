"""RNF002 nas telas da v2.0: axe-core (WCAG 2.2 A/AA, 0 violações) e reflow a 320 px."""

import pytest
from django.urls import reverse

from .test_acessibilidade_e2e import SENHA, _entrar, _verificar, dados_demo  # noqa: F401 - fixture reutilizada

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]


def _preparar():
    """Reauditoria concluída, verificação automática com alertas e um rascunho do checklist."""
    from apps.auditorias import acompanhamento
    from apps.auditorias.models import Auditoria, NaoConformidade, VerificacaoAutomatica
    from apps.auditorias.servicos import DadosAvaliacao, concluir_auditoria, registrar_avaliacao
    from apps.auditorias.verificacao import simplificar
    from apps.normas import servicos
    from apps.normas.models import BaseNormativa

    concluida = Auditoria.objects.get(status="CONCLUIDA")
    andamento = Auditoria.objects.get(status="EM_ANDAMENTO")
    auditora = concluida.auditor
    nova = acompanhamento.iniciar_reauditoria(concluida, auditora)
    for pagina in nova.paginas.all():
        for criterio in nova.base.criterios.all():
            registrar_avaliacao(nova, criterio, pagina, auditora, DadosAvaliacao(status="CONFORME"))
    concluir_auditoria(nova)
    acompanhamento.aplicar_reauditoria(nova, auditora)
    VerificacaoAutomatica.objects.create(
        auditoria=andamento,
        pagina=andamento.paginas.first(),
        situacao="CONCLUIDA",
        versao_axe="4.10.0",
        violacoes=[
            simplificar(
                {
                    "id": "image-alt",
                    "impact": "critical",
                    "help": "Images must have alternative text",
                    "helpUrl": "https://dequeuniversity.com/rules/axe/4.10/image-alt",
                    "tags": ["wcag2a", "wcag111"],
                    "nodes": [{"target": ["#logo"], "html": "<img>"}],
                }
            )
        ],
    )
    rascunho = servicos.criar_rascunho(BaseNormativa.objects.get(vigente=True), nome="Checklist em revisão", versao="2.1")
    return {
        "concluida": concluida,
        "reauditoria": nova,
        "andamento": andamento,
        "nc": NaoConformidade.objects.filter(resultado__auditoria=concluida).first(),
        "rascunho": rascunho,
    }


def test_novas_telas_do_auditor(page, live_server, dados_demo):  # noqa: F811
    d = _preparar()
    base = live_server.url
    page.goto(base + reverse("termos"))
    _verificar(page, "termo de uso e privacidade")
    _entrar(page, base, "auditora@exemplo.org")
    criterio_111 = d["andamento"].base.criterios.get(codigo="1.1.1")
    pagina = d["andamento"].paginas.first()
    telas = {
        "versões do checklist": reverse("normas:versoes"),
        "checklist v2.0": reverse("normas:versao", args=[d["concluida"].base_id]),
        "plano de correção": reverse("auditorias:correcoes", args=[d["concluida"].pk]),
        "atualizar correção": reverse("auditorias:correcao", args=[d["nc"].pk]),
        "comparação com a anterior": reverse("auditorias:comparacao", args=[d["reauditoria"].pk]),
        "evolução do projeto": reverse("projetos:evolucao", args=[d["concluida"].projeto_id]),
        "checklist com verificação automática": reverse("auditorias:checklist", args=[d["andamento"].pk]) + f"?pagina={pagina.pk}",
        "avaliação com alertas do axe": reverse("auditorias:avaliar", args=[d["andamento"].pk, criterio_111.pk, pagina.pk]),
        "avaliação pré-preenchida": reverse("auditorias:avaliar", args=[d["andamento"].pk, criterio_111.pk, pagina.pk]) + "?sugestao=1",
        "configurar duas etapas": reverse("contas:configurar_2fa"),
        "excluir conta": reverse("contas:excluir_conta"),
        "aceite do termo": reverse("contas:termo"),
    }
    for rotulo, caminho in telas.items():
        page.goto(base + caminho)
        _verificar(page, rotulo)


def test_novas_telas_do_gestor(page, live_server, dados_demo):  # noqa: F811
    from django.contrib.auth import get_user_model

    d = _preparar()
    base = live_server.url
    _entrar(page, base, "gestor@exemplo.org")
    auditora = get_user_model().objects.get(username="auditora@exemplo.org")
    criterio = d["rascunho"].criterios.first()
    telas = {
        "trilha de atividades": reverse("atividades:lista"),
        "rascunho do checklist": reverse("normas:versao", args=[d["rascunho"].pk]),
        "incluir critério": reverse("normas:incluir_criterio", args=[d["rascunho"].pk]),
        "alterar critério": reverse("normas:alterar_criterio", args=[d["rascunho"].pk, criterio.pk]),
        "alterar acesso de usuário": reverse("contas:alterar_usuario", args=[auditora.pk]),
        "plano de correção (gestor)": reverse("auditorias:correcoes", args=[d["concluida"].pk]),
    }
    for rotulo, caminho in telas.items():
        page.goto(base + caminho)
        _verificar(page, rotulo)


def test_tela_de_orgaos_do_administrador(page, live_server, dados_demo):  # noqa: F811
    base = live_server.url
    _entrar(page, base, "admin@exemplo.org")
    page.goto(base + reverse("contas:orgaos"))
    _verificar(page, "órgãos")
    page.get_by_role("button", name="Cadastrar órgão").click()
    _verificar(page, "órgãos com erro de validação")


@pytest.mark.parametrize("tela", ["correcoes", "evolucao", "versao", "atividades"])
def test_reflow_a_320_px_nas_telas_novas(page, live_server, dados_demo, tela):  # noqa: F811
    d = _preparar()
    page.set_viewport_size({"width": 320, "height": 800})
    base = live_server.url
    _entrar(page, base, "gestor@exemplo.org")
    caminho = {
        "correcoes": reverse("auditorias:correcoes", args=[d["concluida"].pk]),
        "evolucao": reverse("projetos:evolucao", args=[d["concluida"].projeto_id]),
        "versao": reverse("normas:versao", args=[d["concluida"].base_id]),
        "atividades": reverse("atividades:lista"),
    }[tela]
    page.goto(base + caminho)
    largura, viewport = page.evaluate("() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    culpados = page.evaluate(
        """() => [...document.querySelectorAll('body *')]
            .filter(e => e.getBoundingClientRect().right > document.documentElement.clientWidth + 1)
            .filter(e => !e.closest('.menu ul'))
            .slice(0, 5).map(e => e.tagName + '.' + e.className + ' ' + Math.round(e.getBoundingClientRect().right))"""
    )
    assert largura <= viewport, f"{tela}: página com {largura} px em viewport de {viewport} px; elementos: {culpados}"
