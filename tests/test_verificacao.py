"""ADR-12 — verificação automática com axe-core: segurança (SSRF), mapeamento WCAG e fluxo nas telas."""

import socket

import pytest
from django.urls import reverse

from apps.auditorias import verificacao
from apps.auditorias.models import VerificacaoAutomatica
from apps.tarefas.models import Tarefa

VIOLACAO_AXE = {
    "id": "image-alt",
    "impact": "critical",
    "help": "Images must have alternative text",
    "description": "Ensure <img> elements have alternative text",
    "helpUrl": "https://dequeuniversity.com/rules/axe/4.10/image-alt",
    "tags": ["cat.text-alternatives", "wcag2a", "wcag111", "section508"],
    "nodes": [{"target": ["#logo"], "html": '<img src="logo.png">', "failureSummary": "Fix any of the following..."}],
}


def _resultado_falso(url):
    return {"violacoes": [verificacao.simplificar(VIOLACAO_AXE)], "versao_axe": "4.10.0"}


@pytest.fixture
def axe_falso(monkeypatch, settings):
    settings.VERIFICACAO_PERMITIR_REDE_LOCAL = False
    monkeypatch.setattr(verificacao, "ferramenta_disponivel", lambda: True)
    monkeypatch.setattr(verificacao, "analisar_url", _resultado_falso)
    monkeypatch.setattr(verificacao, "resolver", lambda *a: {"93.184.216.34"})


# ------------------------------------------------------------------ unidades


@pytest.mark.parametrize(
    "tags, codigos",
    [
        (["wcag111"], ["1.1.1"]),
        (["wcag1410"], ["1.4.10"]),
        (["wcag258", "wcag2aa"], ["2.5.8"]),
        (["wcag2411"], ["2.4.11"]),
        (["wcag21aa", "best-practice"], []),
    ],
)
def test_codigos_das_tags(tags, codigos):
    assert verificacao.codigos_das_tags(tags) == codigos


@pytest.mark.parametrize(
    "ip, interno",
    [
        ("10.0.0.5", True),
        ("192.168.1.1", True),
        ("127.0.0.1", True),
        ("169.254.169.254", True),  # metadados de nuvem
        ("::1", True),
        ("::ffff:10.0.0.1", True),
        ("0.0.0.0", True),  # noqa: S104 - é o valor testado, não um bind
        ("8.8.8.8", False),
        ("2001:4860:4860::8888", False),
    ],
)
def test_endereco_interno(ip, interno):
    assert verificacao._endereco_interno(ip) is interno


def test_url_interna_e_recusada(monkeypatch, settings):
    settings.VERIFICACAO_PERMITIR_REDE_LOCAL = False
    monkeypatch.setattr(verificacao, "resolver", lambda *a: {"10.1.2.3"})
    with pytest.raises(verificacao.UrlNaoPermitida, match="rede interna"):
        verificacao.validar_url_publica("https://intranet.exemplo.gov.br/")


def test_qualquer_endereco_interno_entre_varios_recusa(monkeypatch, settings):
    settings.VERIFICACAO_PERMITIR_REDE_LOCAL = False
    monkeypatch.setattr(verificacao, "resolver", lambda *a: {"8.8.8.8", "127.0.0.1"})
    with pytest.raises(verificacao.UrlNaoPermitida):
        verificacao.validar_url_publica("https://dns-rebinding.exemplo/")


@pytest.mark.parametrize("url", ["ftp://exemplo.gov.br/", "file:///etc/passwd", "javascript:alert(1)", "https://"])
def test_esquema_invalido_e_recusado(url, settings):
    settings.VERIFICACAO_PERMITIR_REDE_LOCAL = True
    with pytest.raises(verificacao.UrlNaoPermitida):
        verificacao.validar_url_publica(url)


def test_host_inexistente(monkeypatch, settings):
    settings.VERIFICACAO_PERMITIR_REDE_LOCAL = False

    def falhar(*a, **k):
        raise socket.gaierror("x")

    monkeypatch.setattr(verificacao, "resolver", falhar)
    with pytest.raises(verificacao.UrlNaoPermitida, match="encontrar o endereço"):
        verificacao.validar_url_publica("https://nao-existe.invalid/")


def test_simplificar_limita_elementos():
    v = dict(VIOLACAO_AXE, nodes=[{"target": [f"#e{i}"], "html": "x" * 999} for i in range(15)])
    s = verificacao.simplificar(v)
    assert s["n_elementos"] == 15 and len(s["elementos"]) == verificacao.MAX_ELEMENTOS
    assert len(s["elementos"][0]["html"]) == 300 and s["wcag"] == ["1.1.1"]


def test_texto_da_sugestao():
    descricao, observacao = verificacao.texto_da_sugestao([verificacao.simplificar(VIOLACAO_AXE)])
    assert "Images must have alternative text (1 elemento)." == descricao and "#logo" in observacao


# ------------------------------------------------------------------ execução


def test_executar_grava_resultado(axe_falso, auditoria):
    v = VerificacaoAutomatica.objects.create(auditoria=auditoria, pagina=auditoria.paginas.first())
    verificacao.executar(v)
    assert v.situacao == v.CONCLUIDA and v.versao_axe == "4.10.0" and v.total_elementos == 1
    c111 = auditoria.base.criterios.get(codigo="1.1.1")
    c143 = auditoria.base.criterios.get(codigo="1.4.3")
    assert len(verificacao.violacoes_do_criterio(v, c111)) == 1 and verificacao.violacoes_do_criterio(v, c143) == []


def test_executar_registra_falha_sem_lancar(axe_falso, auditoria, monkeypatch):
    monkeypatch.setattr(verificacao, "analisar_url", lambda url: (_ for _ in ()).throw(TimeoutError()))
    v = VerificacaoAutomatica.objects.create(auditoria=auditoria, pagina=auditoria.paginas.first())
    verificacao.executar(v)
    assert v.situacao == v.FALHOU and "Não foi possível abrir" in v.erro


# ------------------------------------------------------------------ telas


def test_fluxo_completo_nas_telas(axe_falso, cliente_auditor, auditoria):
    pagina = auditoria.paginas.first()
    r = cliente_auditor.post(reverse("auditorias:verificar", args=[auditoria.pk, pagina.pk]), follow=True)
    corpo = r.content.decode()
    assert "Verificação automática concluída: 1 tipo(s)" in corpo
    assert "Verificação automática: 1 alerta" in corpo

    criterio = auditoria.base.criterios.get(codigo="1.1.1")
    url = reverse("auditorias:avaliar", args=[auditoria.pk, criterio.pk, pagina.pk])
    corpo = cliente_auditor.get(url).content.decode()
    assert "Alertas da verificação automática" in corpo and "image-alt" in corpo and "Preencher com os alertas" in corpo
    form = cliente_auditor.get(url + "?sugestao=1").context["form"]
    assert form.initial["status"] == "NAO_CONFORME" and "#logo" in form.initial["observacao"]


def test_criterio_sem_relacao_nao_mostra_alerta(axe_falso, cliente_auditor, auditoria):
    pagina = auditoria.paginas.first()
    cliente_auditor.post(reverse("auditorias:verificar", args=[auditoria.pk, pagina.pk]))
    criterio = auditoria.base.criterios.get(codigo="2.4.2")
    corpo = cliente_auditor.get(reverse("auditorias:avaliar", args=[auditoria.pk, criterio.pk, pagina.pk])).content.decode()
    assert "Alertas da verificação automática" not in corpo


def test_em_segundo_plano_o_worker_executa(axe_falso, cliente_auditor, auditoria, settings):
    from django.core.management import call_command

    settings.TAREFAS_EM_SEGUNDO_PLANO = True
    pagina = auditoria.paginas.first()
    r = cliente_auditor.post(reverse("auditorias:verificar", args=[auditoria.pk, pagina.pk]), follow=True)
    assert "Atualize a página" in r.content.decode()
    v = VerificacaoAutomatica.objects.get()
    assert v.situacao == v.PENDENTE and Tarefa.objects.filter(tipo="verificacao.executar").exists()
    r = cliente_auditor.post(reverse("auditorias:verificar", args=[auditoria.pk, pagina.pk]), follow=True)
    assert "em andamento" in r.content.decode() and VerificacaoAutomatica.objects.count() == 1
    call_command("processar_tarefas", uma_vez=True)
    v.refresh_from_db()
    assert v.situacao == v.CONCLUIDA


def test_url_interna_e_recusada_na_tela(axe_falso, cliente_auditor, auditoria, monkeypatch):
    monkeypatch.setattr(verificacao, "resolver", lambda *a: {"192.168.0.10"})
    pagina = auditoria.paginas.first()
    r = cliente_auditor.post(reverse("auditorias:verificar", args=[auditoria.pk, pagina.pk]), follow=True)
    assert "rede interna" in r.content.decode() and not VerificacaoAutomatica.objects.exists()


def test_ferramenta_ausente(cliente_auditor, auditoria, monkeypatch):
    monkeypatch.setattr(verificacao, "ferramenta_disponivel", lambda: False)
    pagina = auditoria.paginas.first()
    r = cliente_auditor.post(reverse("auditorias:verificar", args=[auditoria.pk, pagina.pk]), follow=True)
    assert "não está instalada" in r.content.decode()


def test_so_participante_verifica(axe_falso, client, auditoria, outro_auditor, gestor):
    pagina = auditoria.paginas.first()
    for usuario in (outro_auditor, gestor):
        client.force_login(usuario)
        assert client.post(reverse("auditorias:verificar", args=[auditoria.pk, pagina.pk])).status_code == 403


def test_auditoria_concluida_nao_verifica(axe_falso, cliente_auditor, auditoria):
    from apps.auditorias.models import Auditoria

    Auditoria.objects.filter(pk=auditoria.pk).update(status=Auditoria.CONCLUIDA)
    pagina = auditoria.paginas.first()
    r = cliente_auditor.post(reverse("auditorias:verificar", args=[auditoria.pk, pagina.pk]), follow=True)
    assert "já foi concluída" in r.content.decode()


def test_validacao_usa_o_resolvedor_proprio(monkeypatch, settings):
    """Os testes simulam DNS por `verificacao.resolver`, sem trocar socket.getaddrinfo do processo (o banco usa)."""
    settings.VERIFICACAO_PERMITIR_REDE_LOCAL = False
    monkeypatch.setattr(verificacao, "resolver", lambda host, porta: {"93.184.216.34"} if host == "portal.exemplo" else set())
    assert verificacao.validar_url_publica("https://portal.exemplo/a") == "https://portal.exemplo/a"
    with pytest.raises(verificacao.UrlNaoPermitida):
        verificacao.validar_url_publica("https://vazio.exemplo/")
