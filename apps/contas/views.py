import logging
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Q
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import TemplateView

from apps.atividades.registro import registrar

from .email import enviar_link_redefinicao, notificar_decisao_cadastro, notificar_novo_cadastro
from .forms import (
    AlterarSenhaForm,
    AlterarUsuarioForm,
    AnaliseCadastroForm,
    CadastroForm,
    EntrarForm,
    NovaSenhaForm,
    OrgaoForm,
    RecuperarSenhaForm,
)
from .models import Cadastro, Orgao, TentativaLogin
from .perfis import PERFIS, PermissaoMixin, filtrar_por_orgao, orgao_de, perfil_de, ve_todos_os_orgaos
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
                cadastro = solicitar_cadastro(
                    email=d["email"],
                    senha=d["password1"],
                    nome=d["first_name"],
                    sobrenome=d["last_name"],
                    perfil=d["perfil"],
                    orgao=d["orgao"],
                    instituicao=d.get("instituicao", ""),
                )
            except ValidationError as erro:
                form.add_error(None, erro)
            else:
                registrar(request, "cadastro_solicitado", cadastro.usuario.email, usuario=cadastro.usuario, objeto=cadastro)
                notificar_novo_cadastro(cadastro, request)
                return redirect("contas:cadastro_enviado")
        return render(request, self.template_name, {"form": form}, status=400)


class CadastroEnviadoView(TemplateView):
    template_name = "contas/cadastro_enviado.html"


def usuarios_gerenciaveis(gestor):
    """Usuários (não superusuários) do órgão do gestor; todos, para o superusuário."""
    qs = get_user_model().objects.filter(is_superuser=False)
    return filtrar_por_orgao(qs, gestor, "perfil_acessasus__orgao")


def cadastros_gerenciaveis(gestor):
    return filtrar_por_orgao(Cadastro.objects.all(), gestor)


class UsuariosView(PermissaoMixin, View):
    """Cadastros pendentes e usuários existentes (Gestor de TI)."""

    acao_requerida = "usuario.gerenciar"
    template_name = "contas/usuarios.html"

    def get(self, request):
        pendentes = (
            cadastros_gerenciaveis(request.user)
            .filter(situacao=Cadastro.PENDENTE)
            .select_related("usuario", "orgao")
            .order_by("solicitado_em")
        )
        usuarios = (
            usuarios_gerenciaveis(request.user)
            .select_related("cadastro", "perfil_acessasus__orgao")
            .prefetch_related("groups")
            .order_by("first_name", "username")
        )
        busca = request.GET.get("q", "").strip()
        if busca:
            usuarios = usuarios.filter(Q(username__icontains=busca) | Q(first_name__icontains=busca) | Q(last_name__icontains=busca))
        pagina = Paginator(usuarios, 15).get_page(request.GET.get("pagina"))
        for u in pagina:
            u.perfil = perfil_de(u)
        contexto = {"pendentes": pendentes, "pagina": pagina, "busca": busca, "perfis": PERFIS}
        contexto["mostrar_orgao"] = ve_todos_os_orgaos(request.user)
        contexto["orgao"] = orgao_de(request.user)
        return render(request, self.template_name, contexto)


class AnalisarCadastroView(PermissaoMixin, View):
    acao_requerida = "usuario.gerenciar"

    def post(self, request, pk):
        cadastro = get_object_or_404(cadastros_gerenciaveis(request.user).select_related("usuario"), pk=pk)
        form = AnaliseCadastroForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Escolha o perfil a conceder antes de aprovar.")
            return redirect("contas:usuarios")
        nome = cadastro.usuario.get_full_name() or cadastro.usuario.email
        try:
            if form.cleaned_data["decisao"] == AnaliseCadastroForm.APROVAR:
                aprovar_cadastro(cadastro, form.cleaned_data["perfil"], request.user)
                registrar(request, "cadastro_aprovado", f"{cadastro.usuario.email} como {form.cleaned_data['perfil']}", objeto=cadastro)
                messages.success(request, f"Cadastro de {nome} aprovado como {form.cleaned_data['perfil']}.")
            else:
                recusar_cadastro(cadastro, request.user)
                registrar(request, "cadastro_recusado", cadastro.usuario.email, objeto=cadastro)
                messages.success(request, f"Cadastro de {nome} recusado.")
        except ValidationError as erro:
            messages.error(request, erro.messages[0])
        else:
            if not notificar_decisao_cadastro(cadastro, request):
                messages.warning(request, f"Não foi possível avisar {nome} por e-mail. Informe a decisão por outro canal.")
        return redirect("contas:usuarios")


class AlterarUsuarioView(PermissaoMixin, View):
    acao_requerida = "usuario.gerenciar"
    template_name = "contas/usuario_form.html"

    def _usuario(self, pk):
        return get_object_or_404(usuarios_gerenciaveis(self.request.user), pk=pk)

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
                registrar(request, "usuario_alterado", f"{usuario.email}: {form.cleaned_data['perfil']}", objeto=usuario)
                messages.success(request, f"Dados de acesso de {usuario.get_full_name() or usuario.email} atualizados.")
                return redirect("contas:usuarios")
        return render(request, self.template_name, {"alvo": usuario, "form": form}, status=400)


class EnviarRedefinicaoView(PermissaoMixin, View):
    """Gestor de TI envia ao usuário um link para cadastrar nova senha (sem nunca ver a senha)."""

    acao_requerida = "usuario.gerenciar"

    def post(self, request, pk):
        usuario = get_object_or_404(usuarios_gerenciaveis(request.user), pk=pk)
        if not usuario.is_active or not usuario.email:
            messages.error(request, "Só contas ativas e com e-mail podem receber o link de redefinição.")
        elif enviar_link_redefinicao(usuario, request):
            logger.info("link de redefinicao enviado pelo gestor usuario=%s por=%s", usuario.pk, request.user.pk)
            registrar(request, "link_redefinicao_enviado", usuario.email, objeto=usuario)
            messages.success(request, f"Link de redefinição de senha enviado para {usuario.email}.")
        else:
            messages.error(request, "Não foi possível enviar o e-mail. Verifique a configuração com: python manage.py testar_email")
        return redirect("contas:alterar_usuario", pk=usuario.pk)


class OrgaosView(PermissaoMixin, View):
    """Administrador da plataforma cadastra e edita os órgãos (ADR-09)."""

    acao_requerida = "orgao.gerenciar"
    template_name = "contas/orgaos.html"

    def _render(self, request, form, editando=None, status=200):
        from django.db.models import Count

        orgaos = Orgao.objects.annotate(n_membros=Count("membros", distinct=True), n_projetos=Count("projetos", distinct=True))
        return render(request, self.template_name, {"orgaos": orgaos, "form": form, "editando": editando}, status=status)

    def get(self, request):
        editando = Orgao.objects.filter(pk=request.GET.get("editar")).first() if request.GET.get("editar", "").isdigit() else None
        return self._render(request, OrgaoForm(instance=editando), editando)

    def post(self, request):
        editando = Orgao.objects.filter(pk=request.POST.get("id")).first() if request.POST.get("id", "").isdigit() else None
        form = OrgaoForm(request.POST, instance=editando)
        if form.is_valid():
            orgao = form.save()
            registrar(request, "orgao_salvo", str(orgao), objeto=orgao)
            messages.success(request, f"Órgão “{orgao}” {'atualizado' if editando else 'cadastrado'}.")
            return redirect("contas:orgaos")
        return self._render(request, form, editando, status=400)


class MinhaContaView(LoginRequiredMixin, View):
    template_name = "contas/minha_conta.html"

    def get(self, request):
        return render(request, self.template_name, {"form": AlterarSenhaForm(request.user)})

    def post(self, request):
        form = AlterarSenhaForm(request.user, request.POST)
        if form.is_valid():
            usuario = form.save()
            update_session_auth_hash(request, usuario)
            registrar(request, "senha_alterada")
            messages.success(request, "Senha alterada.")
            return redirect("contas:minha_conta")
        return render(request, self.template_name, {"form": form}, status=400)


def ip_cliente(request) -> str:
    from apps.atividades.registro import ip_cliente as _ip

    return _ip(request) or "desconhecido"


class RecuperarSenhaView(PasswordResetView):
    """Envia o link de redefinição de senha por e-mail (RF006).

    - Limita pedidos por IP e por e-mail (reaproveita o contador `TentativaLogin`, compartilhado entre workers).
    - Mostra sempre a mesma confirmação, exista ou não a conta.
    - Com ACESSASUS_URL_PUBLICA definida, o link usa esse endereço (útil atrás de proxy).
    """

    form_class = RecuperarSenhaForm
    template_name = "registration/password_reset_form.html"
    email_template_name = "registration/password_reset_email.txt"
    html_email_template_name = "registration/password_reset_email.html"
    subject_template_name = "registration/password_reset_subject.txt"
    success_url = reverse_lazy("password_reset_done")

    def form_valid(self, form):
        limite = settings.RECUPERACAO_MAX_PEDIDOS
        chave_ip = f"recuperacao-ip:{ip_cliente(self.request)}"
        if TentativaLogin.esta_bloqueado(chave_ip, limite):
            logger.warning("recuperacao de senha limitada por ip")
            form.add_error(None, "Muitas solicitações de recuperação a partir desta rede. Aguarde 15 minutos e tente de novo.")
            return self.render_to_response(self.get_context_data(form=form), status=429)
        TentativaLogin.registrar_falha(chave_ip)
        chave_email = f"recuperacao-email:{form.cleaned_data['email']}"
        if TentativaLogin.esta_bloqueado(chave_email, limite):
            logger.warning("recuperacao de senha limitada por e-mail")  # resposta igual: não revela nada
            return HttpResponseRedirect(self.get_success_url())
        TentativaLogin.registrar_falha(chave_email)
        url_publica = urlsplit(settings.ACESSASUS_URL_PUBLICA) if settings.ACESSASUS_URL_PUBLICA else None
        form.save(
            domain_override=url_publica.netloc if url_publica else None,
            use_https=url_publica.scheme == "https" if url_publica else self.request.is_secure(),
            token_generator=self.token_generator,
            from_email=self.from_email,
            email_template_name=self.email_template_name,
            subject_template_name=self.subject_template_name,
            request=self.request,
            html_email_template_name=self.html_email_template_name,
            extra_email_context={"validade_horas": settings.PASSWORD_RESET_TIMEOUT // 3600},
        )
        return HttpResponseRedirect(self.get_success_url())


class RecuperarSenhaEnviadoView(PasswordResetDoneView):
    template_name = "registration/password_reset_done.html"


class NovaSenhaView(PasswordResetConfirmView):
    form_class = NovaSenhaForm
    template_name = "registration/password_reset_confirm.html"
    success_url = reverse_lazy("password_reset_complete")

    def form_valid(self, form):
        resposta = super().form_valid(form)
        TentativaLogin.limpar(form.user.get_username())  # nova senha desfaz um bloqueio de login anterior
        registrar(self.request, "senha_redefinida", usuario=form.user)
        logger.info("senha redefinida por e-mail usuario=%s", form.user.pk)
        return resposta


class SenhaRedefinidaView(PasswordResetCompleteView):
    template_name = "registration/password_reset_complete.html"


def acesso_negado(request, exception=None):
    return render(request, "403.html", status=403)


def erro_interno(request):
    """Página 500 sem depender de banco ou de context processors (que podem ser a causa do erro)."""
    from django.http import HttpResponseServerError
    from django.template import loader

    return HttpResponseServerError(loader.get_template("500.html").render())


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
    corpo = {"status": "ok" if status == 200 else "erro", "banco": banco}
    if banco == "ok":
        from apps.tarefas.fila import em_segundo_plano, estado_da_fila

        fila = estado_da_fila()
        corpo["fila"] = {
            **fila,
            "modo": "segundo_plano" if em_segundo_plano() else "imediato",
            "situacao": "atrasada" if fila["atraso_segundos"] > 600 else "ok",
        }
    return JsonResponse(corpo, status=status)
