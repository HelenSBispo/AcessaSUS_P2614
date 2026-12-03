"""Plano de correção, reauditoria, comparação e evolução (depois da conclusão)."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from apps.atividades.registro import registrar
from apps.contas.perfis import PermissaoMixin, negar, pode_ver_auditoria, possui_permissao
from apps.projetos.views import _projeto

from . import acompanhamento
from .forms import CorrecaoForm
from .models import Auditoria, NaoConformidade
from .views import _auditoria_visivel


def _pode_editar_correcao(usuario, auditoria) -> bool:
    return auditoria.concluida and possui_permissao(usuario, "correcao.gerenciar") and pode_ver_auditoria(usuario, auditoria)


class PlanoCorrecaoView(PermissaoMixin, View):
    acao_requerida = "auditoria.consultar"

    def get(self, request, pk):
        auditoria = _auditoria_visivel(request, pk)
        todas = list(
            NaoConformidade.objects.filter(resultado__auditoria=auditoria).select_related(
                "resultado__criterio", "resultado__pagina", "correcao_atualizada_por"
            )
        )
        filtro = request.GET.get("situacao", "")
        visiveis = [n for n in todas if not filtro or (n.atrasada if filtro == "ATRASADA" else n.situacao_correcao == filtro)]
        ordem = {"ALTA": 0, "MEDIA": 1, "BAIXA": 2}
        visiveis.sort(key=lambda n: (ordem[n.nivel_severidade], -n.pontuacao_severidade, n.resultado.criterio.ordem))
        return render(
            request,
            "auditorias/correcoes.html",
            {
                "auditoria": auditoria,
                "ncs": visiveis,
                "resumo": acompanhamento.resumo_correcoes(todas),
                "filtro": filtro,
                "situacoes": NaoConformidade.SITUACOES_CORRECAO,
                "pode_editar": _pode_editar_correcao(request.user, auditoria),
            },
        )


class CorrecaoView(PermissaoMixin, View):
    acao_requerida = "correcao.gerenciar"
    template_name = "auditorias/correcao_form.html"

    def _nc(self, request, pk):
        nc = get_object_or_404(NaoConformidade.objects.select_related("resultado__auditoria__projeto", "resultado__criterio"), pk=pk)
        auditoria = nc.resultado.auditoria
        if not pode_ver_auditoria(request.user, auditoria):
            negar(request.user, "correcao.gerenciar")
        return nc, auditoria

    def get(self, request, pk):
        nc, auditoria = self._nc(request, pk)
        if not auditoria.concluida:
            messages.error(request, "O plano de correção começa quando a auditoria é concluída.")
            return redirect("auditorias:checklist", pk=auditoria.pk)
        inicial = {
            "situacao": nc.situacao_correcao,
            "responsavel": nc.responsavel_correcao,
            "prazo": nc.prazo_correcao,
            "observacao": nc.observacao_correcao,
        }
        return render(request, self.template_name, {"nc": nc, "auditoria": auditoria, "form": CorrecaoForm(initial=inicial)})

    def post(self, request, pk):
        nc, auditoria = self._nc(request, pk)
        form = CorrecaoForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            try:
                acompanhamento.atualizar_correcao(
                    nc, request.user, situacao=d["situacao"], responsavel=d["responsavel"], prazo=d["prazo"], observacao=d["observacao"]
                )
            except ValidationError as erro:
                form.add_error(None, erro)
            else:
                desc = f"{nc.resultado.criterio.codigo} em {nc.resultado.pagina.nome_rota}: {nc.get_situacao_correcao_display()}"
                registrar(request, "correcao_atualizada", desc, objeto=auditoria)
                messages.success(
                    request, f"{nc.resultado.criterio.codigo}: situação da correção atualizada para {nc.get_situacao_correcao_display()}."
                )
                return redirect("auditorias:correcoes", pk=auditoria.pk)
        return render(request, self.template_name, {"nc": nc, "auditoria": auditoria, "form": form}, status=400)


class ReauditarView(PermissaoMixin, View):
    acao_requerida = "auditoria.executar"

    def post(self, request, pk):
        anterior = _auditoria_visivel(request, pk)
        try:
            nova = acompanhamento.iniciar_reauditoria(anterior, request.user)
        except ValidationError as erro:
            messages.error(request, " ".join(erro.messages))
            return redirect("relatorios:consulta", pk=anterior.pk)
        registrar(request, "reauditoria_iniciada", f"Auditoria #{nova.pk} a partir da #{anterior.pk}", objeto=nova)
        messages.success(
            request,
            f"Reauditoria criada com o checklist v{nova.base.versao}. Ao concluir, as correções confirmadas entram no plano anterior.",
        )
        return redirect("auditorias:checklist", pk=nova.pk)


class ComparacaoView(PermissaoMixin, View):
    acao_requerida = "auditoria.consultar"

    def get(self, request, pk):
        atual = _auditoria_visivel(request, pk)
        if not atual.origem_id:
            messages.error(request, "Esta auditoria não é uma reauditoria.")
            return redirect("relatorios:consulta", pk=atual.pk)
        anterior = atual.origem
        if not pode_ver_auditoria(request.user, anterior):
            negar(request.user, "auditoria.consultar")
        comparacao = acompanhamento.comparar(anterior, atual)
        return render(request, "auditorias/comparacao.html", {"c": comparacao, "atual": atual, "anterior": anterior})


class EvolucaoView(PermissaoMixin, View):
    acao_requerida = "projeto.ver"

    def get(self, request, pk):
        projeto = _projeto(request, pk)
        auditorias = [
            a
            for a in Auditoria.objects.filter(projeto=projeto, status=Auditoria.CONCLUIDA).select_related("base", "auditor", "projeto")
            if pode_ver_auditoria(request.user, a)
        ]
        pontos = acompanhamento.evolucao(auditorias)
        maior = max((p.total_ncs for p in pontos), default=0) or 1
        todas = {"total": 0, "corrigidas": 0, "atrasadas": 0}
        for p in pontos:
            todas["total"] += p.correcao["total"]
            todas["corrigidas"] += p.correcao["por_situacao"]["CORRIGIDA"]
            todas["atrasadas"] += p.correcao["atrasadas"]
        todas["percentual"] = round(100 * todas["corrigidas"] / todas["total"]) if todas["total"] else 0
        for p in pontos:
            p.largura = round(100 * p.total_ncs / maior)
        from apps.normas.models import CriterioNormativo

        return render(
            request,
            "projetos/evolucao.html",
            {"projeto": projeto, "pontos": pontos, "principios": CriterioNormativo.PRINCIPIOS, "correcao_total": todas},
        )
