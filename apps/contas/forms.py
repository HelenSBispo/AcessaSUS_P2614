from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, PasswordResetForm, SetPasswordForm
from django.template.loader import render_to_string

from apps.formularios import SemDoisPontos

from .email import enviar_email
from .models import Cadastro, Orgao, TentativaLogin
from .perfis import PERFIS

MENSAGEM_GENERICA = "E-mail ou senha inválidos. Verifique os dados e tente novamente."
MENSAGEM_PENDENTE = "Seu cadastro ainda aguarda aprovação do Gestor de TI. Você poderá entrar assim que ele for aprovado."
MENSAGEM_RECUSADO = "Seu cadastro não foi aprovado. Procure o Gestor de TI responsável pela sua equipe."


class EntrarForm(SemDoisPontos, AuthenticationForm):
    """Login por e-mail (usado como username) com bloqueio após tentativas (RNF007, RA-02)."""

    username = forms.CharField(label="E-mail", widget=forms.EmailInput(attrs={"autocomplete": "username", "autofocus": True}))
    error_messages = {
        "invalid_login": MENSAGEM_GENERICA,
        "inactive": MENSAGEM_GENERICA,
        "bloqueado": "Acesso bloqueado temporariamente por excesso de tentativas. Tente novamente em 15 minutos.",
        "pendente": MENSAGEM_PENDENTE,
        "recusado": MENSAGEM_RECUSADO,
    }

    def clean(self):
        identificador = self.data.get("username", "")
        if TentativaLogin.esta_bloqueado(identificador):
            raise forms.ValidationError(self.error_messages["bloqueado"], code="bloqueado")
        self._verificar_cadastro_inativo(identificador, self.data.get("password", ""))
        try:
            dados = super().clean()
        except forms.ValidationError:
            TentativaLogin.registrar_falha(identificador)
            raise
        TentativaLogin.limpar(identificador)
        return dados

    def _verificar_cadastro_inativo(self, identificador: str, senha: str) -> None:
        """Informa a situação do cadastro só depois de conferir a senha (não revela se o e-mail existe)."""
        usuario = get_user_model().objects.filter(username__iexact=identificador.strip(), is_active=False).first()
        if not usuario or not usuario.check_password(senha):
            return
        cadastro = getattr(usuario, "cadastro", None)
        if cadastro and cadastro.situacao == Cadastro.PENDENTE:
            raise forms.ValidationError(self.error_messages["pendente"], code="pendente")
        if cadastro and cadastro.situacao == Cadastro.RECUSADO:
            raise forms.ValidationError(self.error_messages["recusado"], code="recusado")


class CadastroForm(SemDoisPontos, forms.Form):
    """Autocadastro (RF007). A conta nasce inativa e só é liberada após aprovação."""

    first_name = forms.CharField(label="Nome", max_length=150, widget=forms.TextInput(attrs={"autocomplete": "given-name"}))
    last_name = forms.CharField(label="Sobrenome", max_length=150, widget=forms.TextInput(attrs={"autocomplete": "family-name"}))
    email = forms.EmailField(
        label="E-mail institucional",
        help_text="Será o seu login. Use o e-mail da sua equipe ou órgão.",
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    orgao = forms.ModelChoiceField(
        label="Órgão",
        queryset=Orgao.objects.filter(ativo=True),
        empty_label="Selecione o seu órgão",
        help_text="O Gestor de TI do órgão escolhido analisa o seu pedido. Você só verá os dados deste órgão.",
    )
    instituicao = forms.CharField(label="Equipe ou setor", max_length=150, required=False)
    perfil = forms.ChoiceField(
        label="Perfil de acesso desejado",
        choices=[(p, p) for p in PERFIS],
        widget=forms.RadioSelect,
        help_text="Auditor executa auditorias. Gestor de TI consulta resultados, exporta relatórios e aprova cadastros.",
    )
    password1 = forms.CharField(
        label="Senha",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Mínimo de 8 caracteres, sem ser apenas números nem parecida com seus dados.",
    )
    password2 = forms.CharField(label="Confirme a senha", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    aceite = forms.BooleanField(
        label=(
            "Li e aceito o termo de uso e a política de privacidade, "
            "e não registrarei dados pessoais de pacientes na plataforma (RN04, LGPD)."
        ),
        error_messages={"required": "É preciso aceitar este compromisso para criar a conta."},
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if get_user_model().objects.filter(username__iexact=email).exists():
            raise forms.ValidationError("Já existe uma conta com este e-mail. Use Entrar ou procure o Gestor de TI.")
        return email

    def clean(self):
        dados = super().clean()
        p1, p2 = dados.get("password1"), dados.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "As senhas não coincidem.")
        elif p1:
            provisorio = get_user_model()(
                username=dados.get("email", ""), email=dados.get("email", ""), first_name=dados.get("first_name", "")
            )
            try:
                password_validation.validate_password(p1, provisorio)
            except forms.ValidationError as erro:
                self.add_error("password1", erro)
        return dados


class AnaliseCadastroForm(SemDoisPontos, forms.Form):
    """Decisão do Gestor de TI sobre um cadastro pendente."""

    APROVAR, RECUSAR = "aprovar", "recusar"
    decisao = forms.ChoiceField(choices=[(APROVAR, "Aprovar"), (RECUSAR, "Recusar")])
    perfil = forms.ChoiceField(label="Perfil concedido", choices=[(p, p) for p in PERFIS], required=False)

    def clean(self):
        dados = super().clean()
        if dados.get("decisao") == self.APROVAR and not dados.get("perfil"):
            self.add_error("perfil", "Escolha o perfil a conceder.")
        return dados


class AlterarUsuarioForm(SemDoisPontos, forms.Form):
    perfil = forms.ChoiceField(label="Perfil", choices=[(p, p) for p in PERFIS])
    ativo = forms.BooleanField(label="Conta ativa", required=False)


class AlterarSenhaForm(SemDoisPontos, PasswordChangeForm):
    pass


class RecuperarSenhaForm(SemDoisPontos, PasswordResetForm):
    """Pedido de link de recuperação de senha (RF006).

    A resposta da tela é sempre a mesma, exista ou não a conta (não revela e-mails cadastrados).
    Falhas de SMTP são registradas no log com a dica de correção, sem erro 500 para o usuário.
    """

    email = forms.EmailField(
        label="E-mail",
        max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True}),
    )

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def send_mail(self, subject_template_name, email_template_name, context, from_email, to_email, html_email_template_name=None):
        enviar_email(
            assunto=render_to_string(subject_template_name, context),
            destinatarios=[to_email],
            template_texto=email_template_name,
            template_html=html_email_template_name,
            contexto=context,
        )


class NovaSenhaForm(SemDoisPontos, SetPasswordForm):
    """Definição da nova senha a partir do link recebido por e-mail."""


class OrgaoForm(SemDoisPontos, forms.ModelForm):
    class Meta:
        model = Orgao
        fields = ["nome", "sigla", "ativo"]
        help_texts = {"ativo": "Órgãos inativos não aparecem no autocadastro; os dados existentes são mantidos."}


class DadosPessoaisForm(SemDoisPontos, forms.Form):
    first_name = forms.CharField(label="Nome", max_length=150, widget=forms.TextInput(attrs={"autocomplete": "given-name"}))
    last_name = forms.CharField(label="Sobrenome", max_length=150, widget=forms.TextInput(attrs={"autocomplete": "family-name"}))


class TrocaEmailForm(SemDoisPontos, forms.Form):
    novo_email = forms.EmailField(
        label="Novo e-mail",
        help_text="Enviaremos um link de confirmação para o novo endereço. O login muda só depois da confirmação.",
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    senha_atual = forms.CharField(label="Senha atual", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))

    def __init__(self, usuario, *args, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)

    def clean_senha_atual(self):
        senha = self.cleaned_data["senha_atual"]
        if not self.usuario.check_password(senha):
            raise forms.ValidationError("Senha incorreta.")
        return senha

    def clean_novo_email(self):
        from .lgpd import validar_novo_email

        return validar_novo_email(self.usuario, self.cleaned_data["novo_email"])


class ExcluirContaForm(SemDoisPontos, forms.Form):
    senha_atual = forms.CharField(label="Senha atual", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))
    confirmo = forms.BooleanField(
        label="Entendo que não poderei mais entrar e que meu nome e e-mail serão removidos de forma definitiva.",
        error_messages={"required": "Marque a confirmação para continuar."},
    )

    def __init__(self, usuario, *args, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)

    def clean_senha_atual(self):
        senha = self.cleaned_data["senha_atual"]
        if not self.usuario.check_password(senha):
            raise forms.ValidationError("Senha incorreta.")
        return senha


class CodigoDoisFatoresForm(SemDoisPontos, forms.Form):
    codigo = forms.CharField(
        label="Código de verificação",
        max_length=12,
        help_text="Os 6 dígitos do aplicativo autenticador, ou um código de recuperação (ex.: abcd-efgh).",
        widget=forms.TextInput(attrs={"autocomplete": "one-time-code", "inputmode": "text", "autofocus": True, "spellcheck": "false"}),
    )
