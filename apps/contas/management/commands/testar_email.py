"""Diagnóstico da configuração de e-mail: `python manage.py testar_email voce@exemplo.org`."""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.contas.email import diagnosticar_erro_smtp, enviar_email


def _mascarar(segredo: str) -> str:
    return "(vazia)" if not segredo else f"{'*' * 8} ({len(segredo)} caracteres)"


class Command(BaseCommand):
    help = "Mostra a configuração de e-mail em uso e envia uma mensagem de teste (recuperação de senha, avisos de cadastro)."

    def add_arguments(self, parser):
        parser.add_argument("destinatario", help="Endereço que deve receber a mensagem de teste.")

    def handle(self, *args, destinatario, **opcoes):
        self.stdout.write("Configuração de e-mail em uso:")
        for rotulo, valor in [
            ("Backend", settings.EMAIL_BACKEND),
            ("Servidor", f"{settings.EMAIL_HOST or '(não definido)'}:{settings.EMAIL_PORT}"),
            ("Segurança", "SSL (implícito)" if settings.EMAIL_USE_SSL else "STARTTLS" if settings.EMAIL_USE_TLS else "nenhuma"),
            ("Usuário", settings.EMAIL_HOST_USER or "(não definido)"),
            ("Senha", _mascarar(settings.EMAIL_HOST_PASSWORD)),
            ("Remetente", settings.DEFAULT_FROM_EMAIL),
            ("Tempo limite", f"{settings.EMAIL_TIMEOUT} s"),
        ]:
            self.stdout.write(f"  {rotulo:<12} {valor}")
        if "console" in settings.EMAIL_BACKEND:
            self.stdout.write(
                self.style.WARNING("\nAtenção: sem DJANGO_EMAIL_HOST, o e-mail só é impresso neste terminal (nada é enviado de verdade).")
            )
        try:
            enviar_email(
                assunto="Teste de envio — AcessaSUS",
                destinatarios=[destinatario],
                template_texto="contas/email/teste.txt",
                template_html="contas/email/teste.html",
                contexto={"servidor": settings.EMAIL_HOST},
                falhar=True,
            )
        except Exception as erro:
            raise CommandError(f"Falha no envio: {erro.__class__.__name__}: {erro}\nDica: {diagnosticar_erro_smtp(erro)}") from erro
        self.stdout.write(self.style.SUCCESS(f"\nMensagem de teste enviada para {destinatario}. Confira também a caixa de spam."))
