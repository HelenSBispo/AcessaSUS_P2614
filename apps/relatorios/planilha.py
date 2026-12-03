"""Exportação das não conformidades em planilha (CSV para qualquer programa, XLSX para Excel/LibreOffice).

Inclui a situação do plano de correção, por isso é gerada a cada pedido (não é cacheada como o relatório).
"""

from __future__ import annotations

import csv
import io

from apps.auditorias.models import ResultadoChecklist

COLUNAS = [
    "Severidade",
    "Pontuação",
    "Critério",
    "Pergunta",
    "Referências",
    "Princípio",
    "Nível",
    "Página",
    "URL",
    "Falha encontrada",
    "Impacto",
    "Alcance",
    "Evidências",
    "Situação da correção",
    "Responsável",
    "Prazo",
    "Observação da correção",
]


def _texto_seguro(valor) -> str:
    """Evita injeção de fórmulas ao abrir no Excel/LibreOffice (CSV injection)."""
    texto = "" if valor is None else str(valor)
    return "'" + texto if texto[:1] in ("=", "+", "-", "@", "\t", "\r") else texto


def linhas(auditoria) -> list[list[str]]:
    resultado = []
    for r in auditoria.listar_apontamentos_por_severidade():
        nc = r.nao_conformidade
        evidencias = " | ".join(str(e) for e in nc.evidencias.all())
        resultado.append(
            [
                nc.get_nivel_severidade_display(),
                nc.pontuacao_severidade,
                r.criterio.codigo,
                r.criterio.titulo,
                r.criterio.referencias_normativas,
                r.criterio.get_principio_display(),
                r.criterio.nivel_exigido,
                r.pagina.nome_rota,
                r.pagina.url,
                nc.descricao_falha,
                nc.get_impacto_usuario_display(),
                nc.get_alcance_barreira_display(),
                evidencias,
                nc.get_situacao_correcao_display(),
                nc.responsavel_correcao,
                nc.prazo_correcao.strftime("%d/%m/%Y") if nc.prazo_correcao else "",
                nc.observacao_correcao,
            ]
        )
    return resultado


def gerar_csv(auditoria) -> bytes:
    """CSV com BOM e ponto e vírgula: abre direto no Excel em português."""
    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    escritor.writerow(COLUNAS)
    for linha in linhas(auditoria):
        escritor.writerow([_texto_seguro(v) for v in linha])
    return ("﻿" + buffer.getvalue()).encode("utf-8")


def gerar_xlsx(auditoria) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    livro = Workbook()
    aba = livro.active
    aba.title = "Não conformidades"
    aba.append(COLUNAS)
    for celula in aba[1]:
        celula.font = Font(bold=True)
    for linha in linhas(auditoria):
        aba.append([v if isinstance(v, int) else _texto_seguro(v) for v in linha])
    aba.freeze_panes = "A2"
    aba.auto_filter.ref = aba.dimensions
    larguras = [11, 10, 9, 40, 24, 15, 7, 20, 35, 50, 30, 30, 50, 18, 22, 11, 40]
    for i, largura in enumerate(larguras, start=1):
        aba.column_dimensions[get_column_letter(i)].width = largura
    for linha in aba.iter_rows(min_row=2):
        for celula in linha:
            celula.alignment = Alignment(wrap_text=True, vertical="top")

    resumo = livro.create_sheet("Resumo")
    resultados = list(auditoria.resultados.all())
    for rotulo, valor in [
        ("Projeto", auditoria.projeto.nome),
        ("Órgão", str(auditoria.projeto.orgao)),
        ("Auditoria", f"#{auditoria.pk}"),
        ("Checklist", str(auditoria.base)),
        ("Concluída em", auditoria.data_conclusao.strftime("%d/%m/%Y") if auditoria.data_conclusao else ""),
        ("Avaliações", len(resultados)),
        ("Conformes", sum(1 for r in resultados if r.status == ResultadoChecklist.CONFORME)),
        ("Não conformes", sum(1 for r in resultados if r.status == ResultadoChecklist.NAO_CONFORME)),
        ("Não aplicáveis", sum(1 for r in resultados if r.status == ResultadoChecklist.NAO_APLICAVEL)),
    ]:
        resumo.append([rotulo, valor])
    resumo.column_dimensions["A"].width = 18
    resumo.column_dimensions["B"].width = 60
    saida = io.BytesIO()
    livro.save(saida)
    return saida.getvalue()
