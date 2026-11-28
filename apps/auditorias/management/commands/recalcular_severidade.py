"""Recalcula a severidade gravada das não conformidades com a regra vigente (DT-04, QS-13).

Uso após mudar pesos/faixas/piso em apps/severidade/regra.py (ex.: validação Q01):
    python manage.py recalcular_severidade --simular   # só mostra o que mudaria
    python manage.py recalcular_severidade             # grava e invalida relatórios gerados
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.auditorias.models import Auditoria, NaoConformidade
from apps.auditorias.sinais import severidade_recalculada
from apps.severidade.regra import calcular_severidade


class Command(BaseCommand):
    help = "Recalcula pontuação e nível de severidade das não conformidades com a regra atual."

    def add_arguments(self, parser):
        parser.add_argument("--simular", action="store_true", help="Não grava; apenas lista as diferenças.")

    def handle(self, *args, simular=False, **options):
        alteradas, auditorias = 0, {}
        with transaction.atomic():
            for nc in NaoConformidade.objects.select_related("resultado__auditoria", "resultado__criterio"):
                novo = calcular_severidade(nc.impacto_usuario, nc.alcance_barreira)
                if (novo.pontuacao, novo.nivel) == (nc.pontuacao_severidade, nc.nivel_severidade):
                    continue
                alteradas += 1
                self.stdout.write(
                    f"NC #{nc.pk} ({nc.resultado.criterio.codigo}, auditoria #{nc.resultado.auditoria_id}): "
                    f"{nc.nivel_severidade}/{nc.pontuacao_severidade} -> {novo.nivel}/{novo.pontuacao}"
                )
                if not simular:
                    NaoConformidade.objects.filter(pk=nc.pk).update(pontuacao_severidade=novo.pontuacao, nivel_severidade=novo.nivel)
                    auditorias[nc.resultado.auditoria_id] = nc.resultado.auditoria
            invalidados = 0
            if not simular:
                for auditoria in auditorias.values():
                    respostas = severidade_recalculada.send(sender=Auditoria, auditoria=auditoria)
                    invalidados += sum(r or 0 for _f, r in respostas)
        verbo = "mudariam" if simular else "atualizadas"
        self.stdout.write(
            self.style.SUCCESS(f"{alteradas} não conformidade(s) {verbo}; {invalidados} documento(s) de relatório invalidado(s).")
        )
