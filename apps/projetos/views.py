from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView

from apps.atividades.registro import registrar
from apps.contas.perfis import PermissaoMixin, filtrar_por_orgao, negar, orgao_de, possui_permissao, ve_todos_os_orgaos

from .forms import PaginaForm, ProjetoForm
from .models import Pagina, Projeto


def projetos_visiveis(usuario):
    """Projetos do órgão do usuário (todos, para o superusuário)."""
    return filtrar_por_orgao(Projeto.objects.all(), usuario)


def _projeto(request, pk) -> Projeto:
    return get_object_or_404(projetos_visiveis(request.user), pk=pk)


def _pagina(request, pk, pagina_id) -> Pagina:
    return get_object_or_404(Pagina, pk=pagina_id, projeto=_projeto(request, pk))


class ProjetoListaView(PermissaoMixin, ListView):
    acao_requerida = "projeto.ver"
    model = Projeto
    template_name = "projetos/lista.html"
    context_object_name = "projetos"
    paginate_by = 10  # DT-08

    def get_queryset(self):
        qs = projetos_visiveis(self.request.user).annotate(
            n_paginas=Count("paginas", distinct=True), n_auditorias=Count("auditorias", distinct=True)
        )
        busca = self.request.GET.get("q", "").strip()
        if busca:
            qs = qs.filter(Q(nome__icontains=busca) | Q(esfera_orgao__icontains=busca))
        return qs.order_by("nome")

    def get_context_data(self, **kwargs):
        return super().get_context_data(busca=self.request.GET.get("q", "").strip(), **kwargs)


class ProjetoCriarView(PermissaoMixin, CreateView):
    acao_requerida = "projeto.editar"
    model = Projeto
    form_class = ProjetoForm
    template_name = "projetos/form.html"

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "usuario": self.request.user}

    def form_valid(self, form):
        form.instance.criado_por = self.request.user
        if not ve_todos_os_orgaos(self.request.user):
            orgao = orgao_de(self.request.user)
            if orgao is None:
                form.add_error(None, "Sua conta não está vinculada a um órgão. Procure o administrador da plataforma.")
                return self.form_invalid(form)
            form.instance.orgao = orgao
        resposta = super().form_valid(form)
        registrar(self.request, "projeto_criado", self.object.nome, objeto=self.object)
        messages.success(self.request, "Projeto cadastrado. Agora adicione as páginas a auditar.")
        return resposta

    def get_success_url(self):
        return reverse("projetos:detalhe", kwargs={"pk": self.object.pk})


class ProjetoEditarView(PermissaoMixin, UpdateView):
    acao_requerida = "projeto.editar"
    model = Projeto
    form_class = ProjetoForm
    template_name = "projetos/form.html"

    def get_queryset(self):
        return projetos_visiveis(self.request.user)

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "usuario": self.request.user}

    def form_valid(self, form):
        registrar(self.request, "projeto_editado", form.instance.nome, objeto=form.instance)
        messages.success(self.request, "Projeto atualizado.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("projetos:detalhe", kwargs={"pk": self.object.pk})


class ProjetoRemoverView(PermissaoMixin, View):
    acao_requerida = "projeto.editar"

    def post(self, request, pk):
        projeto = _projeto(request, pk)
        if not projeto.pode_ser_removido:
            messages.error(request, "Este projeto já tem auditorias e não pode ser removido.")
            return redirect("projetos:detalhe", pk=pk)
        nome = projeto.nome
        registrar(request, "projeto_removido", projeto.nome, orgao=projeto.orgao)
        projeto.delete()
        messages.success(request, f"Projeto “{nome}” removido.")
        return redirect("projetos:lista")


class ProjetoDetalheView(PermissaoMixin, View):
    """Detalhe do projeto e inclusão de páginas (UC-01)."""

    acao_requerida = "projeto.ver"
    template_name = "projetos/detalhe.html"

    def _render(self, request, projeto, form, status=200):
        paginas = projeto.paginas.annotate(n_auditorias=Count("auditorias"))
        auditorias = projeto.auditorias.select_related("auditor", "base")[:5]
        return render(
            request, self.template_name, {"projeto": projeto, "paginas": paginas, "auditorias": auditorias, "form": form}, status=status
        )

    def get(self, request, pk):
        return self._render(request, _projeto(request, pk), PaginaForm())

    def post(self, request, pk):
        if not possui_permissao(request.user, "projeto.editar"):
            negar(request.user, "projeto.editar")
        projeto = _projeto(request, pk)
        form = PaginaForm(request.POST)
        if form.is_valid():
            try:
                projeto.adicionar_pagina(form.cleaned_data["nome_rota"], form.cleaned_data["url"])
            except ValidationError as erro:
                form.add_error("url", erro)
            else:
                registrar(request, "pagina_adicionada", f"{form.cleaned_data['url']} em {projeto.nome}", objeto=projeto)
                messages.success(request, "Página adicionada.")
                return redirect("projetos:detalhe", pk=projeto.pk)
        return self._render(request, projeto, form, status=400)


class PaginaEditarView(PermissaoMixin, View):
    acao_requerida = "projeto.editar"
    template_name = "projetos/pagina_form.html"

    def get(self, request, pk, pagina_id):
        pagina = _pagina(request, pk, pagina_id)
        form = PaginaForm(initial={"nome_rota": pagina.nome_rota, "url": pagina.url})
        return render(request, self.template_name, {"pagina": pagina, "form": form})

    def post(self, request, pk, pagina_id):
        pagina = _pagina(request, pk, pagina_id)
        form = PaginaForm(request.POST)
        if form.is_valid():
            try:
                pagina.atualizar(form.cleaned_data["nome_rota"], form.cleaned_data["url"])
            except ValidationError as erro:
                form.add_error("url", erro)
            else:
                registrar(request, "pagina_editada", f"{pagina.url} em {pagina.projeto.nome}", objeto=pagina.projeto)
                messages.success(request, "Página atualizada.")
                return redirect("projetos:detalhe", pk=pk)
        return render(request, self.template_name, {"pagina": pagina, "form": form}, status=400)


class PaginaRemoverView(PermissaoMixin, View):
    acao_requerida = "projeto.editar"

    def post(self, request, pk, pagina_id):
        pagina = _pagina(request, pk, pagina_id)
        if pagina.em_uso:
            messages.error(request, f"A página “{pagina.nome_rota}” já faz parte de uma auditoria e não pode ser removida.")
        else:
            registrar(request, "pagina_removida", f"{pagina.url} em {pagina.projeto.nome}", objeto=pagina.projeto)
            pagina.delete()
            messages.success(request, f"Página “{pagina.nome_rota}” removida.")
        return redirect("projetos:detalhe", pk=pk)
