"""Envio de e-mail do AcessaSUS: recuperação de senha e avisos de cadastro (RF006, RF007).

- `SMTPBackend` é o backend SMTP do Django com a cadeia de certificados do `certifi`
  somada à do sistema. Isso evita o erro `CERTIFICATE_VERIFY_FAILED` comum no Windows,
  em imagens Docker mínimas e atrás de proxies corporativos.
- `enviar_email` envia texto + HTML e nunca derruba a requisição: falhas são registradas
  no log com uma dica de correção (`diagnosticar_erro_smtp`).
- O comando `python manage.py testar_email destinatario@exemplo.org` usa as mesmas
  funções para validar a configuração antes de colocar o sistema no ar.
"""

from __future__ import annotations

import logging
import smtplib
import socket
import ssl

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.core.mail.backends.smtp import EmailBackend as _SMTPBackendDjango
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.functional import cached_property

logger = logging.getLogger("acessasus.email")


def _cafile_certifi() -> str | None:
    try:
        import certifi
    except ImportError:  # pragma: no cover - certifi está em requirements.txt
        return None
    return certifi.where()


class SMTPBackend(_SMTPBackendDjango):
    """Backend SMTP com verificação de certificado robusta (TLS na 587 ou SSL na 465)."""

    @cached_property
    def ssl_context(self):
        contexto = super().ssl_context
        cafile = getattr(settings, "EMAIL_SSL_CAFILE", "") or _cafile_certifi()
        if cafile:
            contexto.load_verify_locations(cafile=cafile)
        return contexto


def _dicas_smtp(porta) -> list[tuple[type | tuple[type, ...], str]]:
    # A ordem importa: classes mais específicas antes das genéricas (SSLCertVerificationError ⊂ SSLError ⊂ OSError).
    return [
        (
            smtplib.SMTPAuthenticationError,
            "O servidor recusou usuário/senha. No Gmail/Outlook use uma 'senha de app' "
            "(exige verificação em duas etapas), não a senha normal da conta.",
        ),
        (
            smtplib.SMTPSenderRefused,
            "O remetente foi recusado. Use em DJANGO_DEFAULT_FROM_EMAIL o mesmo endereço da conta SMTP (DJANGO_EMAIL_HOST_USER).",
        ),
        (smtplib.SMTPRecipientsRefused, "O destinatário foi recusado pelo servidor SMTP. Confira o endereço."),
        (
            ssl.SSLCertVerificationError,
            "Certificado do servidor SMTP não verificado. Confira DJANGO_EMAIL_HOST ou informe DJANGO_EMAIL_SSL_CAFILE.",
        ),
        (
            ssl.SSLError,
            f"Falha no TLS/SSL na porta {porta}. Use porta 587 com DJANGO_EMAIL_USE_TLS=1 "
            "ou porta 465 com DJANGO_EMAIL_USE_SSL=1 (nunca os dois ao mesmo tempo).",
        ),
        (smtplib.SMTPNotSupportedError, "O servidor não aceita STARTTLS nessa porta. Tente a porta 465 com DJANGO_EMAIL_USE_SSL=1."),
        (
            smtplib.SMTPServerDisconnected,
            f"O servidor encerrou a conexão na porta {porta}. Normalmente é TLS/SSL trocado: "
            "587 → DJANGO_EMAIL_USE_TLS=1; 465 → DJANGO_EMAIL_USE_SSL=1.",
        ),
        (
            socket.gaierror,
            "Não foi possível resolver o endereço do servidor SMTP. Confira DJANGO_EMAIL_HOST e a conexão com a internet.",
        ),
        (TimeoutError, f"Tempo esgotado ao conectar na porta {porta}. A rede ou o firewall podem estar bloqueando a porta SMTP."),
        (
            ConnectionRefusedError,
            f"Conexão recusada na porta {porta}. Confira DJANGO_EMAIL_HOST/DJANGO_EMAIL_PORT e se o servidor está no ar.",
        ),
    ]


def diagnosticar_erro_smtp(erro: BaseException) -> str:
    """Traduz o erro de envio em uma dica objetiva de configuração."""
    for tipos, dica in _dicas_smtp(getattr(settings, "EMAIL_PORT", "?")):
        if isinstance(erro, tipos):
            return dica
    return f"Erro inesperado no envio: {erro.__class__.__name__}: {erro}"


def enviar_email(
    *,
    assunto: str,
    destinatarios: list[str],
    template_texto: str,
    template_html: str | None = None,
    contexto: dict | None = None,
    falhar: bool = False,
) -> bool:
    """Envia um e-mail texto + HTML. Devolve True se enviado; em falha registra no log e devolve False."""
    destinatarios = [d for d in destinatarios if d]
    if not destinatarios:
        return False
    contexto = contexto or {}
    corpo = render_to_string(template_texto, contexto)
    assunto = " ".join(assunto.split())
    html = render_to_string(template_html, contexto) if template_html else ""
    from apps.tarefas.fila import em_segundo_plano, enfileirar

    if em_segundo_plano() and not falhar:
        dados = {"assunto": assunto, "corpo": corpo, "html": html, "remetente": settings.DEFAULT_FROM_EMAIL, "destinatarios": destinatarios}
        enfileirar("email.enviar", dados, max_tentativas=6)
        logger.info("e-mail enfileirado assunto=%r destinatarios=%s", assunto, len(destinatarios))
        return True
    mensagem = EmailMultiAlternatives(assunto, corpo, settings.DEFAULT_FROM_EMAIL, destinatarios)
    if html:
        mensagem.attach_alternative(html, "text/html")
    try:
        mensagem.send()
    except Exception as erro:
        if falhar:
            raise
        logger.error(
            "falha no envio de e-mail assunto=%r destinatarios=%s dica=%s", assunto, len(destinatarios), diagnosticar_erro_smtp(erro)
        )
        logger.debug("detalhe da falha de e-mail", exc_info=True)
        return False
    logger.info("e-mail enviado assunto=%r destinatarios=%s", assunto, len(destinatarios))
    return True


def url_publica(request, nome_rota: str, *args) -> str:
    """URL absoluta para links em e-mails. Usa ACESSASUS_URL_PUBLICA quando definida (atrás de proxy)."""
    caminho = reverse(nome_rota, args=args)
    base = getattr(settings, "ACESSASUS_URL_PUBLICA", "")
    if base:
        return base.rstrip("/") + caminho
    return request.build_absolute_uri(caminho) if request is not None else caminho


# ---------------------------------------------------------------- avisos de cadastro (RF007)


def notificar_novo_cadastro(cadastro, request=None) -> int:
    """Avisa os Gestores de TI ativos de que há um cadastro aguardando aprovação."""
    from django.contrib.auth import get_user_model

    from .perfis import GESTOR_TI

    gestores = list(
        get_user_model()
        .objects.filter(is_active=True, groups__name=GESTOR_TI, perfil_acessasus__orgao_id=cadastro.orgao_id)
        .exclude(email="")
        .values_list("email", flat=True)
        .distinct()
    )
    if not gestores:
        return 0
    contexto = {"cadastro": cadastro, "usuario": cadastro.usuario, "link": url_publica(request, "contas:usuarios")}
    enviados = 0
    for email in gestores:  # um envio por gestor: não expõe os endereços uns aos outros
        enviados += enviar_email(
            assunto="Novo cadastro aguardando aprovação — AcessaSUS",
            destinatarios=[email],
            template_texto="contas/email/novo_cadastro.txt",
            template_html="contas/email/novo_cadastro.html",
            contexto=contexto,
        )
    return enviados


def notificar_decisao_cadastro(cadastro, request=None) -> bool:
    """Avisa o solicitante de que o cadastro foi aprovado ou recusado."""
    from .perfis import perfil_de

    aprovado = cadastro.situacao == cadastro.APROVADO
    contexto = {
        "cadastro": cadastro,
        "usuario": cadastro.usuario,
        "aprovado": aprovado,
        "perfil": perfil_de(cadastro.usuario) if aprovado else None,
        "link": url_publica(request, "contas:entrar"),
    }
    return enviar_email(
        assunto="Seu acesso ao AcessaSUS foi liberado" if aprovado else "Seu cadastro no AcessaSUS não foi aprovado",
        destinatarios=[cadastro.usuario.email],
        template_texto="contas/email/decisao_cadastro.txt",
        template_html="contas/email/decisao_cadastro.html",
        contexto=contexto,
    )


# ---------------------------------------------------------------- redefinição iniciada pelo Gestor de TI


def enviar_link_redefinicao(usuario, request=None) -> bool:
    """Envia ao usuário o mesmo link do "Esqueci minha senha" (usado pelo Gestor de TI na tela Usuários)."""
    from urllib.parse import urlsplit

    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode

    if settings.ACESSASUS_URL_PUBLICA:
        partes = urlsplit(settings.ACESSASUS_URL_PUBLICA)
        protocolo, dominio = partes.scheme, partes.netloc
    elif request is not None:
        protocolo, dominio = request.scheme, request.get_host()
    else:
        protocolo, dominio = "http", "localhost:8000"
    contexto = {
        "user": usuario,
        "uid": urlsafe_base64_encode(force_bytes(usuario.pk)),
        "token": default_token_generator.make_token(usuario),
        "protocol": protocolo,
        "domain": dominio,
        "validade_horas": settings.PASSWORD_RESET_TIMEOUT // 3600,
    }
    return enviar_email(
        assunto=render_to_string("registration/password_reset_subject.txt", contexto),
        destinatarios=[usuario.email],
        template_texto="registration/password_reset_email.txt",
        template_html="registration/password_reset_email.html",
        contexto=contexto,
    )


# ---------------------------------------------------------------- troca de e-mail (LGPD: correção de dados)


def enviar_confirmacao_troca_email(usuario, novo_email: str, request=None) -> bool:
    from .lgpd import gerar_token_troca_email

    token = gerar_token_troca_email(usuario, novo_email)
    contexto = {"usuario": usuario, "novo_email": novo_email, "link": url_publica(request, "contas:confirmar_email", token)}
    return enviar_email(
        assunto="Confirme o seu novo e-mail — AcessaSUS",
        destinatarios=[novo_email],
        template_texto="contas/email/confirmar_email.txt",
        template_html="contas/email/confirmar_email.html",
        contexto=contexto,
    )


def avisar_email_alterado(usuario, email_antigo: str) -> bool:
    """Aviso de segurança ao endereço antigo."""
    return enviar_email(
        assunto="O e-mail da sua conta no AcessaSUS foi alterado",
        destinatarios=[email_antigo],
        template_texto="contas/email/email_alterado.txt",
        contexto={"usuario": usuario, "antigo": email_antigo},
    )
