import logging

from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import TemplateView

from .forms import AlterarSenhaForm, AlterarUsuarioForm, AnaliseCadastroForm, CadastroForm, EntrarForm
from .models import Cadastro
from .perfis import PERFIS, PermissaoMixin, perfil_de
from .servicos import alterar_usuario, aprovar_cadastro, recusar_cadastro, solicitar_cadastro

logger = logging.getLogger("acessasus.acesso")


class EntrarView(LoginView):
    template_name = "contas/entrar.html"
    authentication_form = EntrarForm
    redirect_authenticated_user = True


class SairView(LogoutView):
    pass


class CadastroView(View):
    """Autocadastro público (RF007, UC-07). A conta só é ativada pelo Gestor de TI."""

    template_name = "contas/cadastro.html"

    def get(self, request):
        if request.user.is_authenticated:
            return redirect("painel")
        return render(request, self.template_name, {"form": CadastroForm()})

    def post(self, request):
        if request.user.is_authenticated:
            return redirect("painel")
        form = CadastroForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            try:
                solicitar_cadastro(
                    email=d["email"],
                    senha=d["password1"],
                    nome=d["first_name"],
                    sobrenome=d["last_name"],
                    perfil=d["perfil"],
                    instituicao=d.get("instituicao", ""),
                )
            except ValidationError as erro:
                form.add_error(None, erro)
            else:
                return redirect("contas:cadastro_enviado")
        return render(request, self.template_name, {"form": form}, status=400)


class CadastroEnviadoView(TemplateView):
    template_name = "contas/cadastro_enviado.html"


class UsuariosView(PermissaoMixin, View):
    """Cadastros pendentes e usuários existentes (Gestor de TI)."""

    acao_requerida = "usuario.gerenciar"
    template_name = "contas/usuarios.html"

    def get(self, request):
        pendentes = Cadastro.objects.filter(situacao=Cadastro.PENDENTE).select_related("usuario").order_by("solicitado_em")
        usuarios = (
            get_user_model()
            .objects.filter(is_superuser=False)
            .select_related("cadastro")
            .prefetch_related("groups")
            .order_by("first_name", "username")
        )
        busca = request.GET.get("q", "").strip()
        if busca:
            usuarios = usuarios.filter(Q(username__icontains=busca) | Q(first_name__icontains=busca) | Q(last_name__icontains=busca))
        pagina = Paginator(usuarios, 15).get_page(request.GET.get("pagina"))
        for u in pagina:
            u.perfil = perfil_de(u)
        return render(request, self.template_name, {"pendentes": pendentes, "pagina": pagina, "busca": busca, "perfis": PERFIS})


class AnalisarCadastroView(PermissaoMixin, View):
    acao_requerida = "usuario.gerenciar"

    def post(self, request, pk):
        cadastro = get_object_or_404(Cadastro.objects.select_related("usuario"), pk=pk)
        form = AnaliseCadastroForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Escolha o perfil a conceder antes de aprovar.")
            return redirect("contas:usuarios")
        nome = cadastro.usuario.get_full_name() or cadastro.usuario.email
        try:
            if form.cleaned_data["decisao"] == AnaliseCadastroForm.APROVAR:
                aprovar_cadastro(cadastro, form.cleaned_data["perfil"], request.user)
                messages.success(request, f"Cadastro de {nome} aprovado como {form.cleaned_data['perfil']}.")
            else:
                recusar_cadastro(cadastro, request.user)
                messages.success(request, f"Cadastro de {nome} recusado.")
        except ValidationError as erro:
            messages.error(request, erro.messages[0])
        return redirect("contas:usuarios")


class AlterarUsuarioView(PermissaoMixin, View):
    acao_requerida = "usuario.gerenciar"
    template_name = "contas/usuario_form.html"

    def _usuario(self, pk):
        return get_object_or_404(get_user_model().objects.filter(is_superuser=False), pk=pk)

    def get(self, request, pk):
        usuario = self._usuario(pk)
        form = AlterarUsuarioForm(initial={"perfil": perfil_de(usuario), "ativo": usuario.is_active})
        return render(request, self.template_name, {"alvo": usuario, "form": form})

    def post(self, request, pk):
        usuario = self._usuario(pk)
        form = AlterarUsuarioForm(request.POST)
        if form.is_valid():
            try:
                alterar_usuario(usuario, perfil=form.cleaned_data["perfil"], ativo=form.cleaned_data["ativo"], analista=request.user)
            except ValidationError as erro:
                form.add_error(None, erro)
            else:
                messages.success(request, f"Dados de acesso de {usuario.get_full_name() or usuario.email} atualizados.")
                return redirect("contas:usuarios")
        return render(request, self.template_name, {"alvo": usuario, "form": form}, status=400)


class MinhaContaView(LoginRequiredMixin, View):
    template_name = "contas/minha_conta.html"

    def get(self, request):
        return render(request, self.template_name, {"form": AlterarSenhaForm(request.user)})

    def post(self, request):
        form = AlterarSenhaForm(request.user, request.POST)
        if form.is_valid():
            usuario = form.save()
            update_session_auth_hash(request, usuario)
            messages.success(request, "Senha alterada.")
            return redirect("contas:minha_conta")
        return render(request, self.template_name, {"form": form}, status=400)


def acesso_negado(request, exception=None):
    return render(request, "403.html", status=403)


def saude(request):
    """Health check simples para a demonstração/implantação."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        banco = "ok"
    except Exception:  # pragma: no cover - depende do ambiente
        logger.exception("falha no health check do banco")
        banco = "erro"
    status = 200 if banco == "ok" else 503
    return JsonResponse({"status": "ok" if status == 200 else "erro", "banco": banco}, status=status)
