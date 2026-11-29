from collections import OrderedDict

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import TemplateView

from apps.contas.perfis import GESTOR_TI, PermissaoMixin, negar, perfil_de, pode_ver_auditoria
from apps.normas.models import CriterioNormativo
from apps.projetos.models import Projeto
from apps.severidade.regra import calcular_severidade, matriz_de_severidade

from .forms import AvaliacaoForm, NovaAuditoriaForm
from .models import Auditoria, Evidencia, NaoConformidade, ResultadoChecklist
from .servicos import concluir_auditoria, iniciar_auditoria, registrar_avaliacao

ROTULO_NIVEL = dict(NaoConformidade.NIVEIS)


class PainelView(LoginRequiredMixin, TemplateView):
    template_name = "auditorias/painel.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        usuario = self.request.user
        auditorias = Auditoria.objects.select_related("projeto", "base").annotate(
            n_resultados=Count("resultados", distinct=True),
            n_paginas=Count("paginas", distinct=True),
            n_criterios=Count("base__criterios", distinct=True),
            n_alta=Count("resultados", filter=Q(resultados__nao_conformidade__nivel_severidade="ALTA"), distinct=True),
            n_media=Count("resultados", filter=Q(resultados__nao_conformidade__nivel_severidade="MEDIA"), distinct=True),
            n_baixa=Count("resultados", filter=Q(resultados__nao_conformidade__nivel_severidade="BAIXA"), distinct=True),
        )
        if perfil_de(usuario) != GESTOR_TI and not usuario.is_superuser:
            auditorias = auditorias.filter(auditor=usuario)
        filtro = self.request.GET.get("situacao", "")
        todas = list(auditorias)
        for a in todas:
            a.n_esperado = a.n_paginas * a.n_criterios
            a.percentual = round(100 * a.n_resultados / a.n_esperado) if a.n_esperado else 0
        visiveis = [a for a in todas if not filtro or a.status == filtro]
        pagina = Paginator(visiveis, 10).get_page(self.request.GET.get("pagina"))
        auditorias = todas
        ctx.update(
            pagina=pagina,
            filtro_situacao=filtro,
            situacoes=Auditoria.STATUS,
            n_projetos=Projeto.objects.count(),
            n_andamento=sum(1 for a in auditorias if not a.concluida),
            n_concluidas=sum(1 for a in auditorias if a.concluida),
            n_ncs=sum(a.n_alta + a.n_media + a.n_baixa for a in auditorias),
        )
        return ctx


class NovaAuditoriaView(PermissaoMixin, View):
    acao_requerida = "auditoria.executar"
    template_name = "auditorias/nova.html"

    def get(self, request):
        projeto = Projeto.objects.filter(pk=request.GET.get("projeto")).first() if request.GET.get("projeto") else None
        return render(request, self.template_name, {"form": NovaAuditoriaForm(projeto=projeto), "projeto": projeto})

    def post(self, request):
        form = NovaAuditoriaForm(request.POST)
        if form.is_valid():
            try:
                auditoria = iniciar_auditoria(
                    form.cleaned_data["projeto"], form.cleaned_data["paginas"], form.cleaned_data["base"], request.user
                )
            except ValidationError as erro:
                form.add_error(None, erro)
            else:
                messages.success(request, "Auditoria criada. Situação: Em andamento.")
                return redirect("auditorias:checklist", pk=auditoria.pk)
        return render(request, self.template_name, {"form": form, "projeto": None}, status=400)


def _auditoria_visivel(request, pk) -> Auditoria:
    auditoria = get_object_or_404(Auditoria.objects.select_related("projeto", "base", "auditor"), pk=pk)
    if not pode_ver_auditoria(request.user, auditoria):
        negar(request.user, "auditoria.consultar")
    return auditoria


def _auditoria_executavel(request, pk) -> Auditoria:
    auditoria = _auditoria_visivel(request, pk)
    if auditoria.auditor_id != request.user.pk:
        negar(request.user, "auditoria.executar")
    return auditoria


class ChecklistView(PermissaoMixin, View):
    """Checklist por página, agrupado por princípio (UC-02)."""

    acao_requerida = "auditoria.consultar"
    template_name = "auditorias/checklist.html"

    def get(self, request, pk):
        auditoria = _auditoria_visivel(request, pk)
        paginas = list(auditoria.paginas.all())
        pagina = next((p for p in paginas if str(p.pk) == request.GET.get("pagina")), paginas[0] if paginas else None)
        resultados = {(r.criterio_id, r.pagina_id): r for r in auditoria.resultados.select_related("nao_conformidade")}
        grupos: OrderedDict[str, list] = OrderedDict()
        rotulos = dict(CriterioNormativo.PRINCIPIOS)
        ordem = {v: i for i, (v, _r) in enumerate(CriterioNormativo.PRINCIPIOS)}
        criterios = sorted(auditoria.base.criterios.all(), key=lambda c: (ordem.get(c.principio, 9), c.codigo))
        for criterio in criterios:
            criterio.resultado = resultados.get((criterio.pk, pagina.pk)) if pagina else None
            grupos.setdefault(rotulos.get(criterio.principio, criterio.principio), []).append(criterio)
        for p in paginas:
            p.n_feitos = sum(1 for (_c, pid) in resultados if pid == p.pk)
            p.n_total = len(criterios)
        return render(
            request,
            self.template_name,
            {
                "auditoria": auditoria,
                "paginas": paginas,
                "pagina": pagina,
                "grupos": grupos,
                "feitos": len(resultados),
                "esperado": len(criterios) * len(paginas),
                "percentual": round(100 * len(resultados) / (len(criterios) * len(paginas))) if criterios and paginas else 0,
                "pode_editar": auditoria.auditor_id == request.user.pk and not auditoria.concluida,
            },
        )


class AvaliarView(PermissaoMixin, View):
    """Registro do resultado e, se Não Conforme, da não conformidade (UC-02 passo 5 / UC-03)."""

    acao_requerida = "auditoria.executar"
    template_name = "auditorias/avaliar.html"

    def _contexto(self, request, pk, criterio_id, pagina_id):
        auditoria = _auditoria_executavel(request, pk)
        criterio = get_object_or_404(auditoria.base.criterios, pk=criterio_id)
        pagina = get_object_or_404(auditoria.paginas, pk=pagina_id)
        resultado = (
            ResultadoChecklist.objects.filter(auditoria=auditoria, criterio=criterio, pagina=pagina)
            .select_related("nao_conformidade")
            .first()
        )
        nc = getattr(resultado, "nao_conformidade", None) if resultado else None
        return auditoria, criterio, pagina, resultado, nc

    def get(self, request, pk, criterio_id, pagina_id):
        auditoria, criterio, pagina, resultado, nc = self._contexto(request, pk, criterio_id, pagina_id)
        inicial = {}
        if resultado:
            inicial = {"status": resultado.status, "justificativa": resultado.justificativa}
        if nc:
            inicial.update(descricao=nc.descricao_falha, impacto=nc.impacto_usuario, alcance=nc.alcance_barreira)
        form = AvaliacaoForm(initial=inicial, evidencias_existentes=nc.evidencias.count() if nc else 0)
        return self._render(request, auditoria, criterio, pagina, nc, form)

    def post(self, request, pk, criterio_id, pagina_id):
        auditoria, criterio, pagina, resultado, nc = self._contexto(request, pk, criterio_id, pagina_id)
        if auditoria.concluida:
            messages.error(request, "A auditoria já foi concluída e não pode ser alterada.")
            return redirect("auditorias:checklist", pk=auditoria.pk)
        form = AvaliacaoForm(request.POST, request.FILES, evidencias_existentes=nc.evidencias.count() if nc else 0)
        if form.is_valid():
            try:
                resultado = registrar_avaliacao(auditoria, criterio, pagina, request.user, form.para_dados())
            except ValidationError as erro:
                form.add_error(None, erro)
            else:
                texto = f"{criterio.codigo}: {resultado.get_status_display()} registrado."
                nc = getattr(resultado, "nao_conformidade", None)
                if resultado.status == ResultadoChecklist.NAO_CONFORME and nc:
                    texto += f" Severidade calculada: {nc.get_nivel_severidade_display()} (pontuação {nc.pontuacao_severidade})."
                messages.success(request, texto)
                url = reverse("auditorias:checklist", kwargs={"pk": auditoria.pk})
                return redirect(f"{url}?pagina={pagina.pk}#criterio-{criterio.pk}")
        return self._render(request, auditoria, criterio, pagina, nc, form, status=400)

    def _render(self, request, auditoria, criterio, pagina, nc, form, status=200):
        rotulo_impacto = {k: v.split(" — ")[0] for k, v in NaoConformidade.IMPACTOS}
        rotulo_alcance = {k: v.split(" — ")[0] for k, v in NaoConformidade.ALCANCES}
        matriz = [(i, rotulo_impacto[i], [(a, s, ROTULO_NIVEL[s.nivel]) for a, s in linha]) for i, linha in matriz_de_severidade()]
        return render(
            request,
            self.template_name,
            {
                "auditoria": auditoria,
                "criterio": criterio,
                "pagina": pagina,
                "nc": nc,
                "form": form,
                "evidencias": list(nc.evidencias.all()) if nc else [],
                "matriz": matriz,
                "alcances_rotulos": [(k, rotulo_alcance[k]) for k, _ in NaoConformidade.ALCANCES],
                "impacto_atual": form["impacto"].value() or "",
                "alcance_atual": form["alcance"].value() or "",
            },
            status=status,
        )


class ConcluirView(PermissaoMixin, View):
    acao_requerida = "auditoria.executar"

    def post(self, request, pk):
        auditoria = _auditoria_executavel(request, pk)
        pendencias = concluir_auditoria(auditoria)
        if pendencias:
            return render(request, "auditorias/pendencias.html", {"auditoria": auditoria, "pendencias": pendencias}, status=409)
        from apps.relatorios.geracao import preparar_documentos  # evita dependência circular entre apps

        preparar_documentos(auditoria, request.build_absolute_uri("/"))
        messages.success(request, "Auditoria concluída. O relatório já pode ser exportado.")
        return redirect("relatorios:consulta", pk=auditoria.pk)


class SeveridadePreviaView(PermissaoMixin, View):
    """Prévia da severidade enquanto o auditor escolhe impacto e alcance (UC-03 passo 7)."""

    acao_requerida = "auditoria.executar"

    def get(self, request):
        try:
            s = calcular_severidade(request.GET.get("impacto", ""), request.GET.get("alcance", ""))
        except ValueError:
            return JsonResponse({"erro": "Informe impacto e alcance."}, status=400)
        return JsonResponse({"pontuacao": s.pontuacao, "nivel": s.nivel, "rotulo": ROTULO_NIVEL[s.nivel]})


class EvidenciaArquivoView(PermissaoMixin, View):
    """Serve a captura de tela só a quem pode ver a auditoria (DT-03, ADR-03 revisado)."""

    acao_requerida = "auditoria.consultar"

    def get(self, request, pk):
        evidencia = get_object_or_404(
            Evidencia.objects.select_related("nao_conformidade__resultado__auditoria"), pk=pk, tipo=Evidencia.CAPTURA
        )
        auditoria = evidencia.nao_conformidade.resultado.auditoria
        if not pode_ver_auditoria(request.user, auditoria):
            negar(request.user, "auditoria.consultar")
        if not evidencia.arquivo or not evidencia.arquivo.storage.exists(evidencia.arquivo.name):
            raise Http404("Arquivo da evidência não encontrado.")
        extensao = evidencia.nome_arquivo.rsplit(".", 1)[-1].lower()
        resposta = FileResponse(evidencia.arquivo.open("rb"), content_type=settings.EVIDENCIA_FORMATOS.get(extensao))
        resposta["Content-Disposition"] = f'inline; filename="{evidencia.nome_arquivo}"'
        resposta["X-Content-Type-Options"] = "nosniff"
        resposta["Cache-Control"] = "private, max-age=300"
        return resposta


class EvidenciaRemoverView(PermissaoMixin, View):
    """Remove uma evidência mantendo a RN02 (a não conformidade precisa de ao menos uma)."""

    acao_requerida = "auditoria.executar"

    def post(self, request, pk):
        evidencia = get_object_or_404(Evidencia.objects.select_related("nao_conformidade__resultado"), pk=pk)
        resultado = evidencia.nao_conformidade.resultado
        auditoria = _auditoria_executavel(request, resultado.auditoria_id)
        destino = reverse("auditorias:avaliar", args=[auditoria.pk, resultado.criterio_id, resultado.pagina_id])
        if auditoria.concluida:
            messages.error(request, "A auditoria já foi concluída e não pode ser alterada.")
        elif evidencia.nao_conformidade.evidencias.count() <= 1:
            messages.error(request, "Esta é a única evidência da não conformidade. Registre outra antes de remover esta (RN02).")
        else:
            evidencia.delete()
            messages.success(request, "Evidência removida.")
        return redirect(destino)
