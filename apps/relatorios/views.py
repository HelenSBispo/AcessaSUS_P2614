import logging
import time

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views import View

from apps.atividades.registro import registrar
from apps.auditorias.models import NaoConformidade
from apps.auditorias.views import _auditoria_visivel
from apps.contas.perfis import PermissaoMixin, negar, possui_permissao
from apps.normas.models import CriterioNormativo

from .geracao import obter_documento
from .models import Relatorio

logger = logging.getLogger("acessasus.relatorios")


class ConsultaView(PermissaoMixin, View):
    """Não conformidades ordenadas por severidade, com filtros (UC-04)."""

    acao_requerida = "auditoria.consultar"

    def get(self, request, pk):
        auditoria = _auditoria_visivel(request, pk)
        filtros = {k: request.GET.get(k, "") for k in ("severidade", "pagina", "principio")}
        apontamentos = auditoria.listar_apontamentos_por_severidade(filtros)
        todos = auditoria.listar_apontamentos_por_severidade()
        contagem = {n: todos.filter(nao_conformidade__nivel_severidade=n).count() for n in ("ALTA", "MEDIA", "BAIXA")}
        return render(
            request,
            "relatorios/consulta.html",
            {
                "auditoria": auditoria,
                "apontamentos": apontamentos,
                "contagem": contagem,
                "filtros": filtros,
                "niveis": NaoConformidade.NIVEIS,
                "principios": CriterioNormativo.PRINCIPIOS,
                "paginas": auditoria.paginas.all(),
                "pode_exportar": auditoria.concluida and possui_permissao(request.user, "relatorio.exportar"),
                "pode_reauditar": auditoria.concluida and possui_permissao(request.user, "auditoria.executar"),
                "pendencias": [] if auditoria.concluida else auditoria.verificar_pendencias(),
            },
        )


class ExportarView(PermissaoMixin, View):
    """Exportação em PDF ou HTML somente de auditoria concluída (UC-05, RN06)."""

    acao_requerida = "relatorio.exportar"

    def post(self, request, pk, formato):
        auditoria = _auditoria_visivel(request, pk)
        formato = formato.upper()
        if formato not in dict(Relatorio.FORMATOS):
            negar(request.user, "relatorio.exportar")
        if not auditoria.concluida:
            messages.error(request, "A exportação só é permitida para auditorias concluídas (RN06).")
            return redirect("relatorios:consulta", pk=auditoria.pk)
        inicio = time.perf_counter()
        tipo = "application/pdf" if formato == Relatorio.PDF else "text/html; charset=utf-8"
        try:
            conteudo, reutilizado = obter_documento(auditoria, formato, request.build_absolute_uri("/"))
        except Exception:
            logger.exception("falha ao gerar relatorio auditoria=%s formato=%s", auditoria.pk, formato)
            messages.error(request, "Não foi possível gerar o relatório. Nenhuma emissão foi registrada.")
            return redirect("relatorios:consulta", pk=auditoria.pk)
        duracao = int((time.perf_counter() - inicio) * 1000)
        Relatorio.objects.create(auditoria=auditoria, formato=formato, gerado_por=request.user, duracao_ms=duracao, reutilizado=reutilizado)
        logger.info("relatorio exportado auditoria=%s formato=%s duracao_ms=%s reutilizado=%s", auditoria.pk, formato, duracao, reutilizado)
        registrar(request, "relatorio_exportado", f"Auditoria #{auditoria.pk} em {formato}", objeto=auditoria)
        resposta = HttpResponse(conteudo, content_type=tipo)
        resposta["Content-Disposition"] = f'attachment; filename="acessasus-auditoria-{auditoria.pk}.{formato.lower()}"'
        return resposta


class PlanilhaView(PermissaoMixin, View):
    """Não conformidades e plano de correção em CSV ou XLSX (só auditoria concluída, RN06)."""

    acao_requerida = "relatorio.exportar"
    TIPOS = {
        "csv": "text/csv; charset=utf-8",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }

    def get(self, request, pk, formato):
        from . import planilha

        auditoria = _auditoria_visivel(request, pk)
        formato = formato.lower()
        if formato not in self.TIPOS:
            negar(request.user, "relatorio.exportar")
        if not auditoria.concluida:
            messages.error(request, "A planilha só pode ser baixada de auditorias concluídas (RN06).")
            return redirect("relatorios:consulta", pk=auditoria.pk)
        conteudo = planilha.gerar_csv(auditoria) if formato == "csv" else planilha.gerar_xlsx(auditoria)
        registrar(request, "planilha_exportada", f"Auditoria #{auditoria.pk} em {formato.upper()}", objeto=auditoria)
        logger.info("planilha exportada auditoria=%s formato=%s usuario=%s", auditoria.pk, formato, request.user.pk)
        resposta = HttpResponse(conteudo, content_type=self.TIPOS[formato])
        resposta["Content-Disposition"] = f'attachment; filename="acessasus-auditoria-{auditoria.pk}-nao-conformidades.{formato}"'
        return resposta
