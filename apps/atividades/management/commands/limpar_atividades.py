from django.conf import settings
from django.core.management.base import BaseCommand

from apps.atividades.registro import limpar_antigos


class Command(BaseCommand):
    help = "Apaga registros da trilha de atividades mais antigos que o prazo de retenção (LGPD: necessidade)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dias", type=int, default=None, help=f"Padrão: ATIVIDADES_RETENCAO_DIAS ({settings.ATIVIDADES_RETENCAO_DIAS})."
        )

    def handle(self, *args, dias=None, **opcoes):
        self.stdout.write(f"{limpar_antigos(dias)} registro(s) apagado(s).")
