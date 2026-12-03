"""Telas de versões do checklist: consulta (todos os perfis) e gestão (Gestor de TI)."""

from collections import OrderedDict

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from apps.atividades.registro import registrar
from apps.contas.perfis import PermissaoMixin, possui_permissao

from . import servicos
from .forms import CriterioForm, NovaVersaoForm
from .models import BaseNormativa, CriterioNormativo


def _agrupar(criterios):
    rotulos = dict(CriterioNormativo.PRINCIPIOS)
    grupos: OrderedDict[str, list] = OrderedDict((r, []) for _, r in CriterioNormativo.PRINCIPIOS)
    for c in criterios:
        grupos.setdefault(rotulos.get(c.principio, c.principio), []).append(c)
    return OrderedDict((k, v) for k, v in grupos.items() if v)


def _erro(request, erro: ValidationError) -> None:
    messages.error(request, " ".join(erro.messages))


class VersoesView(PermissaoMixin, View):
    acao_requerida = "projeto.ver"

    def get(self, request):
        versoes = BaseNormativa.objects.annotate(
            n_criterios=Count("criterios", distinct=True), n_auditorias=Count("auditorias", distinct=True)
        ).order_by("-vigente", "-publicada", "-data_publicacao", "-pk")
        pode_gerenciar = possui_permissao(request.user, "checklist.gerenciar")
        return render(request, "normas/versoes.html", {"versoes": versoes, "pode_gerenciar": pode_gerenciar})


class VersaoView(PermissaoMixin, View):
    acao_requerida = "projeto.ver"

    def get(self, request, pk):
        base = get_object_or_404(BaseNormativa.objects.select_related("origem"), pk=pk)
        criterios = list(base.criterios.all())
        contexto = {
            "base": base,
            "grupos": _agrupar(criterios),
            "n_criterios": len(criterios),
            "niveis": {n: sum(1 for c in criterios if c.nivel_exigido == n) for n in ("A", "AA", "AAA")},
            "pode_gerenciar": possui_permissao(request.user, "checklist.gerenciar"),
            "form_versao": NovaVersaoForm(initial={"nome": base.nome}),
        }
        return render(request, "normas/versao.html", contexto)


class NovaVersaoView(PermissaoMixin, View):
    acao_requerida = "checklist.gerenciar"

    def post(self, request, pk):
        origem = get_object_or_404(BaseNormativa, pk=pk)
        form = NovaVersaoForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Informe o nome e o número da nova versão.")
            return redirect("normas:versao", pk=origem.pk)
        try:
            rascunho = servicos.criar_rascunho(origem, **form.cleaned_data)
        except ValidationError as erro:
            _erro(request, erro)
            return redirect("normas:versao", pk=origem.pk)
        registrar(request, "checklist_alterado", f"Criou rascunho v{rascunho.versao} a partir da v{origem.versao}")
        messages.success(request, f"Rascunho da versão {rascunho.versao} criado com os critérios da versão {origem.versao}.")
        return redirect("normas:versao", pk=rascunho.pk)


class CriterioView(PermissaoMixin, View):
    """Incluir (sem cid) ou alterar (com cid) um critério de um rascunho."""

    acao_requerida = "checklist.gerenciar"
    template_name = "normas/criterio_form.html"

    def _objetos(self, pk, cid):
        base = get_object_or_404(BaseNormativa, pk=pk)
        criterio = get_object_or_404(base.criterios, pk=cid) if cid else None
        return base, criterio

    def get(self, request, pk, cid=None):
        base, criterio = self._objetos(pk, cid)
        if base.publicada:
            messages.error(request, "Versões publicadas não podem ser alteradas.")
            return redirect("normas:versao", pk=base.pk)
        inicial = {}
        if criterio:
            inicial = {campo: getattr(criterio, campo) for campo in CriterioForm.base_fields}
        return render(request, self.template_name, {"base": base, "criterio": criterio, "form": CriterioForm(initial=inicial)})

    def post(self, request, pk, cid=None):
        base, criterio = self._objetos(pk, cid)
        form = CriterioForm(request.POST)
        if form.is_valid():
            dados = servicos.DadosCriterio(**form.cleaned_data)
            try:
                if criterio:
                    servicos.alterar_criterio(base, criterio, dados)
                else:
                    servicos.incluir_criterio(base, dados)
            except ValidationError as erro:
                form.add_error(None, erro)
            else:
                registrar(
                    request, "checklist_alterado", f"v{base.versao}: critério {dados.codigo} {'alterado' if criterio else 'incluído'}"
                )
                messages.success(request, f"Critério {dados.codigo} {'alterado' if criterio else 'incluído'}.")
                return redirect("normas:versao", pk=base.pk)
        return render(request, self.template_name, {"base": base, "criterio": criterio, "form": form}, status=400)


class RemoverCriterioView(PermissaoMixin, View):
    acao_requerida = "checklist.gerenciar"

    def post(self, request, pk, cid):
        base = get_object_or_404(BaseNormativa, pk=pk)
        criterio = get_object_or_404(base.criterios, pk=cid)
        codigo = criterio.codigo
        try:
            servicos.remover_criterio(base, criterio)
        except ValidationError as erro:
            _erro(request, erro)
        else:
            registrar(request, "checklist_alterado", f"v{base.versao}: critério {codigo} removido")
            messages.success(request, f"Critério {codigo} removido do rascunho.")
        return redirect("normas:versao", pk=base.pk)


class AcaoVersaoView(PermissaoMixin, View):
    """publicar | vigente | excluir."""

    acao_requerida = "checklist.gerenciar"

    def post(self, request, pk, acao):
        base = get_object_or_404(BaseNormativa, pk=pk)
        try:
            if acao == "publicar":
                servicos.publicar(base, tornar_vigente=request.POST.get("vigente") == "1")
                registrar(request, "checklist_alterado", f"Publicou a v{base.versao}")
                messages.success(request, f"Versão {base.versao} publicada{' e definida como vigente' if base.vigente else ''}.")
            elif acao == "vigente":
                servicos.definir_vigente(base)
                registrar(request, "checklist_alterado", f"Tornou vigente a v{base.versao}")
                messages.success(request, f"A versão {base.versao} agora é a vigente para novas auditorias.")
            elif acao == "excluir":
                versao = base.versao
                servicos.excluir_rascunho(base)
                registrar(request, "checklist_alterado", f"Excluiu o rascunho v{versao}")
                messages.success(request, f"Rascunho da versão {versao} excluído.")
                return redirect("normas:versoes")
            else:
                messages.error(request, "Ação desconhecida.")
        except ValidationError as erro:
            _erro(request, erro)
        return redirect("normas:versao", pk=base.pk)
