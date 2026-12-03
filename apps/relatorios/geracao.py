"""Geração do relatório a partir de um único template HTML (ADR-05, revisado no P4).

P4 (RA-01): o documento de uma auditoria concluída é gerado uma única vez e
gravado em arquivo; as exportações seguintes reutilizam esse arquivo. A geração
acontece logo após a conclusão (aquecimento) ou, se falhar ali, na primeira
exportação.
"""

from __future__ import annotations

import logging
import time

from django.core.files.base import ContentFile
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

logger = logging.getLogger("acessasus.relatorios")


def contexto_relatorio(auditoria) -> dict:
    apontamentos = list(auditoria.listar_apontamentos_por_severidade())
    resultados = list(auditoria.obter_resultados().order_by("pagina_id", "criterio__ordem", "criterio__codigo"))
    return {
        "auditoria": auditoria,
        "apontamentos": apontamentos,
        "resultados": resultados,
        "gerado_em": timezone.localtime(),
        "contagem": {n: sum(1 for a in apontamentos if a.nao_conformidade.nivel_severidade == n) for n in ("ALTA", "MEDIA", "BAIXA")},
        "total_resultados": len(resultados),
        "conformes": sum(1 for r in resultados if r.status == "CONFORME"),
        "nao_aplicaveis": sum(1 for r in resultados if r.status == "NAO_APLICAVEL"),
    }


def gerar_html(auditoria, request=None) -> str:
    return render_to_string("relatorios/documento.html", contexto_relatorio(auditoria), request=request)


def gerar_pdf(html: str, base_url: str) -> bytes:
    from weasyprint import HTML  # import tardio: dependência de sistema (Pango)

    return HTML(string=html, base_url=base_url).write_pdf()


def _gerar(auditoria, formato: str, base_url: str) -> bytes:
    html = gerar_html(auditoria)
    if formato == "PDF":
        return gerar_pdf(html, base_url)
    return html.encode("utf-8")


def _ler(doc) -> bytes | None:
    if doc and doc.arquivo and doc.arquivo.storage.exists(doc.arquivo.name):
        with doc.arquivo.open("rb") as f:
            return f.read()
    return None


def obter_documento(auditoria, formato: str, base_url: str) -> tuple[bytes, bool]:
    """Devolve (conteúdo, reutilizado). Só deve ser chamado para auditoria concluída (RN06).

    Caminho rápido: o arquivo já existe e é lido sem bloqueio. Caso contrário, a linha da
    auditoria é travada (SELECT ... FOR UPDATE) para que, numa rajada de exportações
    simultâneas, só um processo gere o documento e os demais reutilizem o resultado.
    """
    from apps.auditorias.models import Auditoria

    from .models import DocumentoRelatorio

    if not auditoria.concluida:
        raise ValueError("Relatório só pode ser gerado para auditoria concluída (RN06).")
    conteudo = _ler(DocumentoRelatorio.objects.filter(auditoria=auditoria, formato=formato).first())
    if conteudo is not None:
        return conteudo, True
    with transaction.atomic():
        Auditoria.objects.select_for_update().filter(pk=auditoria.pk).first()
        doc = DocumentoRelatorio.objects.filter(auditoria=auditoria, formato=formato).first()
        conteudo = _ler(doc)
        if conteudo is not None:  # outro processo gerou enquanto esperávamos a trava
            return conteudo, True
        if doc:  # registro sem arquivo (volume perdido): gera de novo
            doc.delete()
        inicio = time.perf_counter()
        conteudo = _gerar(auditoria, formato, base_url)
        duracao = int((time.perf_counter() - inicio) * 1000)
        DocumentoRelatorio.objects.create(
            auditoria=auditoria,
            formato=formato,
            arquivo=ContentFile(conteudo, name=f"acessasus-auditoria-{auditoria.pk}.{formato.lower()}"),
            tamanho_bytes=len(conteudo),
            duracao_geracao_ms=duracao,
        )
    logger.info("documento gerado auditoria=%s formato=%s duracao_ms=%s", auditoria.pk, formato, duracao)
    return conteudo, False


def preparar_documentos(auditoria, base_url: str) -> None:
    """Aquecimento logo após a conclusão; falhas não impedem a conclusão."""
    for formato in ("PDF", "HTML"):
        try:
            obter_documento(auditoria, formato, base_url)
        except Exception:
            logger.exception("falha no aquecimento do relatorio auditoria=%s formato=%s", auditoria.pk, formato)


def invalidar_documentos(auditoria) -> int:
    """Remove os documentos gravados (ex.: após recálculo de severidade, DT-04)."""
    from .models import DocumentoRelatorio

    docs = list(DocumentoRelatorio.objects.filter(auditoria=auditoria))
    for doc in docs:
        if doc.arquivo:
            doc.arquivo.delete(save=False)
        doc.delete()
    return len(docs)
