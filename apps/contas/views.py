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
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import TemplateView

from apps.atividades.registro import registrar

from .email import enviar_link_redefinicao, notificar_decisao_cadastro, notificar_novo_cadastro
from .forms import (
    AlterarSenhaForm,
    AlterarUsuarioForm,
    AnaliseCadastroForm,
    CadastroForm,
    CodigoDoisFatoresForm,
    DadosPessoaisForm,
    EntrarForm,
    ExcluirContaForm,
    NovaSenhaForm,
    OrgaoForm,
    RecuperarSenhaForm,
    TrocaEmailForm,
)
from .models import Cadastro, Orgao, TentativaLogin
from .perfis import PERFIS, PermissaoMixin, filtrar_por_orgao, orgao_de, perfil_de, ve_todos_os_orgaos
from .servicos import alterar_usuario, aprovar_cadastro, recusar_cadastro, solicitar_cadastro

logger = logging.getLogger("acessasus.acesso")


class EntrarView(LoginView):
    template_name = "contas/entrar.html"
    authentication_form = EntrarForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        import time

        from . import dois_fatores

        usuario = form.get_user()
        if dois_fatores.ativo_para(usuario):  # senha correta: falta o segundo fator
            self.request.session["2fa_pendente"] = {
                "id": usuario.pk,
                "backend": usuario.backend,
                "next": self.get_success_url(),
                "inicio": time.time(),
            }
            return redirect("contas:verificar_2fa")
        return super().form_valid(form)


PRAZO_SEGUNDO_FATOR = 5 * 60


class VerificarDoisFatoresView(View):
    """Segunda etapa do login: código do aplicativo ou código de recuperação."""

    template_name = "contas/duas_etapas_verificar.html"

    def _pendente(self, request):
        import time

        dados = request.session.get("2fa_pendente")
        if not dados or time.time() - dados.get("inicio", 0) > PRAZO_SEGUNDO_FATOR:
            request.session.pop("2fa_pendente", None)
            return None, None
        usuario = get_user_model().objects.filter(pk=dados["id"], is_active=True).select_related("dois_fatores").first()
        return (usuario, dados) if usuario else (None, None)

    def get(self, request):
        usuario, _ = self._pendente(request)
        if usuario is None:
            messages.error(request, "Entre novamente com e-mail e senha.")
            return redirect("contas:entrar")
        return render(request, self.template_name, {"form": CodigoDoisFatoresForm()})

    def post(self, request):
        from django.contrib.auth import login

        from . import dois_fatores

        usuario, dados = self._pendente(request)
        if usuario is None:
            messages.error(request, "O tempo para digitar o código acabou. Entre novamente com e-mail e senha.")
            return redirect("contas:entrar")
        chave = f"2fa:{usuario.pk}"
        form = CodigoDoisFatoresForm(request.POST)
        if TentativaLogin.esta_bloqueado(chave):
            request.session.pop("2fa_pendente", None)
            messages.error(request, "Muitas tentativas com código errado. Aguarde 15 minutos e entre novamente.")
            return redirect("contas:entrar")
        if form.is_valid():
            registro = usuario.dois_fatores
            codigo = form.cleaned_data["codigo"]
            por_recuperacao = False
            valido = dois_fatores.verificar(registro, codigo)
            if not valido and dois_fatores.usar_codigo_recuperacao(registro, codigo):
                valido = por_recuperacao = True
            if valido:
                TentativaLogin.limpar(chave)
                request.session.pop("2fa_pendente", None)
                login(request, usuario, backend=dados["backend"])
                registrar(request, "login_2fa", "com código de recuperação" if por_recuperacao else "com aplicativo autenticador")
                if por_recuperacao:
                    messages.warning(
                        request,
                        f"Você usou um código de recuperação. Restam {registro.codigos_restantes}. Gere novos em Minha conta.",
                    )
                return redirect(dados.get("next") or "painel")
            TentativaLogin.registrar_falha(chave)
            form.add_error("codigo", "Código incorreto ou expirado.")
        return render(request, self.template_name, {"form": form}, status=400)


class ConfigurarDoisFatoresView(LoginRequiredMixin, View):
    """Ativar (QR code), gerar novos códigos de recuperação ou desativar."""

    template_name = "contas/duas_etapas_configurar.html"

    def _contexto(self, request, form=None):
        from . import dois_fatores

        registro = getattr(request.user, "dois_fatores", None)
        contexto = {
            "registro": registro if registro and registro.ativo else None,
            "obrigatoria": dois_fatores.obrigatoria_para(request.user),
            "form": form or CodigoDoisFatoresForm(),
        }
        if not contexto["registro"]:
            segredo = request.session.get("2fa_segredo") or dois_fatores.gerar_segredo()
            request.session["2fa_segredo"] = segredo
            uri = dois_fatores.uri_provisionamento(segredo, request.user.email or request.user.username)
            contexto.update(qr=dois_fatores.qr_svg(uri), segredo=dois_fatores.segredo_formatado(segredo))
        return contexto

    def get(self, request):
        return render(request, self.template_name, self._contexto(request))

    def post(self, request):
        from . import dois_fatores

        acao = request.POST.get("acao")
        form = CodigoDoisFatoresForm(request.POST)
        registro = getattr(request.user, "dois_fatores", None)
        ativo = bool(registro and registro.ativo)
        if not form.is_valid():
            return render(request, self.template_name, self._contexto(request, form), status=400)
        codigo = form.cleaned_data["codigo"]
        if acao == "ativar" and not ativo:
            novo, codigos = dois_fatores.ativar(request.user, request.session.get("2fa_segredo", ""), codigo)
            if novo:
                request.session.pop("2fa_segredo", None)
                registrar(request, "dois_fatores_ativada")
                messages.success(request, "Verificação em duas etapas ativada.")
                return render(request, "contas/duas_etapas_codigos.html", {"codigos": codigos})
        elif acao == "novos_codigos" and ativo and dois_fatores.verificar(registro, codigo):
            codigos = dois_fatores.gerar_codigos_recuperacao(registro)
            messages.success(request, "Novos códigos de recuperação gerados. Os anteriores deixaram de valer.")
            return render(request, "contas/duas_etapas_codigos.html", {"codigos": codigos})
        elif acao == "desativar" and ativo:
            if dois_fatores.obrigatoria_para(request.user):
                messages.error(request, "Para o seu perfil a verificação em duas etapas é obrigatória.")
                return redirect("contas:configurar_2fa")
            if dois_fatores.verificar(registro, codigo):
                registro.delete()
                registrar(request, "dois_fatores_desativada")
                messages.success(request, "Verificação em duas etapas desativada.")
                return redirect("contas:minha_conta")
        form.add_error("codigo", "Código incorreto ou expirado.")
        return render(request, self.template_name, self._contexto(request, form), status=400)


class RedefinirDoisFatoresView(PermissaoMixin, View):
    """Gestor de TI remove a verificação de um usuário que perdeu o celular; a pessoa configura de novo ao entrar."""

    acao_requerida = "usuario.gerenciar"

    def post(self, request, pk):
        from .models import DoisFatores

        usuario = get_object_or_404(usuarios_gerenciaveis(request.user), pk=pk)
        if usuario.pk == request.user.pk:
            messages.error(request, "Use Minha conta para gerenciar a sua própria verificação.")
        elif DoisFatores.objects.filter(usuario=usuario).delete()[0]:
            registrar(request, "dois_fatores_redefinida", usuario.email, objeto=usuario)
            messages.success(request, f"Verificação em duas etapas de {usuario.email} removida. A pessoa poderá configurar de novo.")
        else:
            messages.info(request, "Este usuário não tinha verificação em duas etapas.")
        return redirect("contas:alterar_usuario", pk=usuario.pk)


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
                from .lgpd import registrar_aceite

                registrar_aceite(cadastro.usuario, ip_cliente(request) if ip_cliente(request) != "desconhecido" else None)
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
    """Dados pessoais, e-mail, senha, verificação em duas etapas e direitos LGPD numa só tela."""

    template_name = "contas/minha_conta.html"

    def _contexto(self, request, **forms):
        usuario = request.user
        from .lgpd import unico_gestor_do_orgao

        contexto = {
            "form_dados": DadosPessoaisForm(initial={"first_name": usuario.first_name, "last_name": usuario.last_name}),
            "form_email": TrocaEmailForm(usuario),
            "form": AlterarSenhaForm(usuario),
            "dois_fatores": getattr(usuario, "dois_fatores", None),
            "unico_gestor": unico_gestor_do_orgao(usuario),
            "aceite": usuario.aceites_termo.first(),
        }
        contexto.update(forms)
        return contexto

    def get(self, request):
        return render(request, self.template_name, self._contexto(request))

    def post(self, request):
        acao = request.POST.get("acao", "senha")
        if acao == "dados":
            form = DadosPessoaisForm(request.POST)
            if form.is_valid():
                request.user.first_name = form.cleaned_data["first_name"].strip()
                request.user.last_name = form.cleaned_data["last_name"].strip()
                request.user.save(update_fields=["first_name", "last_name"])
                registrar(request, "dados_alterados", "Nome e sobrenome")
                messages.success(request, "Dados pessoais atualizados.")
                return redirect("contas:minha_conta")
            return render(request, self.template_name, self._contexto(request, form_dados=form), status=400)
        if acao == "email":
            form = TrocaEmailForm(request.user, request.POST)
            if form.is_valid():
                from .email import enviar_confirmacao_troca_email

                novo = form.cleaned_data["novo_email"]
                if enviar_confirmacao_troca_email(request.user, novo, request):
                    messages.success(
                        request, f"Enviamos um link de confirmação para {novo}. O e-mail da conta muda depois que você clicar nele."
                    )
                else:
                    messages.error(request, "Não foi possível enviar o e-mail de confirmação. Tente novamente mais tarde.")
                return redirect("contas:minha_conta")
            return render(request, self.template_name, self._contexto(request, form_email=form), status=400)
        form = AlterarSenhaForm(request.user, request.POST)
        if form.is_valid():
            usuario = form.save()
            update_session_auth_hash(request, usuario)
            registrar(request, "senha_alterada")
            messages.success(request, "Senha alterada.")
            return redirect("contas:minha_conta")
        return render(request, self.template_name, self._contexto(request, form=form), status=400)


class ConfirmarEmailView(View):
    """Link enviado ao novo e-mail. Funciona mesmo sem estar logado (o token identifica a conta)."""

    def get(self, request, token):
        from .email import avisar_email_alterado
        from .lgpd import confirmar_troca_email

        try:
            usuario, antigo = confirmar_troca_email(token)
        except ValidationError as erro:
            messages.error(request, " ".join(erro.messages))
            return redirect("contas:minha_conta" if request.user.is_authenticated else "contas:entrar")
        registrar(request, "email_alterado", f"{antigo} → {usuario.email}", usuario=usuario)
        avisar_email_alterado(usuario, antigo)
        messages.success(request, f"E-mail confirmado. Agora você entra com {usuario.email}.")
        if request.user.is_authenticated and request.user.pk == usuario.pk:
            return redirect("contas:minha_conta")
        return redirect("contas:entrar")


class MeusDadosView(LoginRequiredMixin, View):
    """LGPD art. 18, II — acesso aos dados pessoais em formato estruturado (JSON)."""

    def post(self, request):
        import json

        from django.http import HttpResponse

        from .lgpd import exportar_dados

        registrar(request, "dados_exportados")
        corpo = json.dumps(exportar_dados(request.user), ensure_ascii=False, indent=2)
        resposta = HttpResponse(corpo, content_type="application/json; charset=utf-8")
        resposta["Content-Disposition"] = 'attachment; filename="acessasus-meus-dados.json"'
        return resposta


class ExcluirContaView(LoginRequiredMixin, View):
    """LGPD art. 18, VI — eliminação por anonimização (as auditorias continuam, sem identificar a pessoa)."""

    template_name = "contas/excluir_conta.html"

    def get(self, request):
        from .lgpd import unico_gestor_do_orgao

        return render(
            request, self.template_name, {"form": ExcluirContaForm(request.user), "unico_gestor": unico_gestor_do_orgao(request.user)}
        )

    def post(self, request):
        from django.contrib.auth import logout

        from .lgpd import anonimizar_conta, unico_gestor_do_orgao

        form = ExcluirContaForm(request.user, request.POST)
        if form.is_valid():
            usuario = request.user
            try:
                anonimizar_conta(usuario)
            except ValidationError as erro:
                form.add_error(None, erro)
            else:
                logout(request)
                from apps.atividades.models import RegistroAtividade

                registrar(None, "conta_excluida", usuario=usuario)  # sem IP: a pessoa não é mais identificável
                RegistroAtividade.objects.filter(usuario=usuario).update(ip=None)
                messages.success(request, "Sua conta foi excluída. Seus dados pessoais foram removidos do AcessaSUS.")
                return redirect("contas:entrar")
        contexto = {"form": form, "unico_gestor": unico_gestor_do_orgao(request.user)}
        return render(request, self.template_name, contexto, status=400)


class TermoView(LoginRequiredMixin, View):
    """Aceite obrigatório da versão vigente do termo de uso antes de usar o sistema."""

    template_name = "contas/termo_aceite.html"

    def get(self, request):
        return render(request, self.template_name, {"proximo": request.GET.get("next", ""), "versao": settings.TERMO_VERSAO})

    def post(self, request):
        from django.utils.http import url_has_allowed_host_and_scheme

        from .lgpd import registrar_aceite

        if request.POST.get("aceito") != "1":
            messages.error(request, "Para continuar usando o AcessaSUS é preciso aceitar o termo.")
            contexto = {"proximo": request.POST.get("next", ""), "versao": settings.TERMO_VERSAO}
            return render(request, self.template_name, contexto, status=400)
        registrar_aceite(request.user, ip_cliente(request) if ip_cliente(request) != "desconhecido" else None)
        request.session["termo_aceito"] = settings.TERMO_VERSAO
        registrar(request, "termo_aceito", f"Versão {settings.TERMO_VERSAO}")
        proximo = request.POST.get("next", "")
        if not url_has_allowed_host_and_scheme(proximo, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
            proximo = reverse("painel")
        return redirect(proximo)


def termos(request):
    """Termo de uso e política de privacidade (público)."""
    return render(request, "contas/termos.html", {"versao": settings.TERMO_VERSAO})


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


def pagina_demo(request):
    """Portal fictício com barreiras propositais para a demonstração da verificação automática (ADR-12)."""
    from django.http import Http404

    if not settings.ACESSASUS_MODO_DEMO:
        raise Http404("Modo de demonstração desligado.")
    return render(request, "demo/pagina_com_barreiras.html")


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
    corpo = {
        "status": "ok" if status == 200 else "erro",
        "versao": settings.ACESSASUS_VERSAO,
        "ambiente": settings.ACESSASUS_AMBIENTE,
        "banco": banco,
    }
    if banco == "ok":
        from apps.tarefas.fila import em_segundo_plano, estado_da_fila

        fila = estado_da_fila()
        corpo["fila"] = {
            **fila,
            "modo": "segundo_plano" if em_segundo_plano() else "imediato",
            "situacao": "atrasada" if fila["atraso_segundos"] > 600 else "ok",
        }
    return JsonResponse(corpo, status=status)
