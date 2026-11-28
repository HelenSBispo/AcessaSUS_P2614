"""DT-04 / QS-13 — recálculo da severidade gravada após mudança da regra."""

from io import StringIO

from django.core.management import call_command

from apps.auditorias.models import Evidencia, NaoConformidade
from apps.auditorias.servicos import DadosAvaliacao, registrar_avaliacao
from apps.relatorios.models import DocumentoRelatorio


def _criar_nc(auditoria, auditor):
    c, p = auditoria.base.criterios.first(), auditoria.paginas.first()
    registrar_avaliacao(
        auditoria,
        c,
        p,
        auditor,
        DadosAvaliacao(
            status="NAO_CONFORME", descricao="x", impacto="MEDIO", alcance="PARCIAL", evidencias=[(Evidencia.OBSERVACAO, "o", None)]
        ),
    )
    return NaoConformidade.objects.get()


def test_sem_mudanca_de_regra_nada_muda(auditoria, auditor):
    _criar_nc(auditoria, auditor)
    saida = StringIO()
    call_command("recalcular_severidade", stdout=saida)
    assert "0 não conformidade(s) atualizadas" in saida.getvalue()


def test_mudanca_de_peso_e_recalculada_e_relatorio_invalidado(auditoria, auditor, monkeypatch):
    nc = _criar_nc(auditoria, auditor)
    assert (nc.nivel_severidade, nc.pontuacao_severidade) == ("MEDIA", 4)
    DocumentoRelatorio.objects.create(auditoria=auditoria, formato="HTML", arquivo="relatorios/x.html")
    monkeypatch.setitem(__import__("apps.severidade.regra", fromlist=["x"]).PESO_IMPACTO, "MEDIO", 4)  # nova regra: 4 × 2 = 8

    simulado = StringIO()
    call_command("recalcular_severidade", "--simular", stdout=simulado)
    nc.refresh_from_db()
    assert nc.pontuacao_severidade == 4 and "MEDIA/4 -> ALTA/8" in simulado.getvalue()

    call_command("recalcular_severidade", stdout=StringIO())
    nc.refresh_from_db()
    assert (nc.nivel_severidade, nc.pontuacao_severidade) == ("ALTA", 8)
    assert not DocumentoRelatorio.objects.exists()
