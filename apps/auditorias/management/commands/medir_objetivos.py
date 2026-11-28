"""Indicadores dos objetivos do projeto a partir do banco (P1 v1.1, §4.2.1).

    python manage.py medir_objetivos [--json]

OBJ01 (a): auditorias concluídas sem combinação critério × página pendente.
OBJ02:     não conformidades sem evidência (meta: zero).
OBJ03 (a): tempo entre a conclusão e o relatório priorizado disponível (meta: ≤ 1 min),
           medido pela diferença entre Auditoria.data_conclusao e o primeiro documento gerado.
"""

import json
import statistics

from django.core.management.base import BaseCommand
from django.db.models import Count, Min

from apps.auditorias.models import Auditoria, NaoConformidade


class Command(BaseCommand):
    help = "Calcula os indicadores OBJ01 (a), OBJ02 e OBJ03 (a) a partir do banco."

    def add_arguments(self, parser):
        parser.add_argument("--json", action="store_true")

    def handle(self, *args, **opts):
        concluidas = list(Auditoria.objects.filter(status=Auditoria.CONCLUIDA))
        completas = [a for a in concluidas if not a.verificar_pendencias()]
        sem_evidencia = NaoConformidade.objects.annotate(n=Count("evidencias")).filter(n=0).count()
        tempos = []
        for a in Auditoria.objects.filter(status=Auditoria.CONCLUIDA).annotate(primeiro=Min("documentos__gerado_em")):
            if a.primeiro and a.data_conclusao:
                tempos.append((a.primeiro - a.data_conclusao).total_seconds())
        dados = {
            "obj01a": {"concluidas": len(concluidas), "sem_pendencias": len(completas)},
            "obj02": {"nao_conformidades": NaoConformidade.objects.count(), "sem_evidencia": sem_evidencia},
            "obj03a": {
                "auditorias_medidas": len(tempos),
                "mediana_s": round(statistics.median(tempos), 2) if tempos else None,
                "maximo_s": round(max(tempos), 2) if tempos else None,
            },
        }
        if opts["json"]:
            self.stdout.write(json.dumps(dados, ensure_ascii=False))
            return
        self.stdout.write(
            f"OBJ01 (a): {dados['obj01a']['sem_pendencias']} de {dados['obj01a']['concluidas']} auditorias concluídas sem pendências"
        )
        self.stdout.write(f"OBJ02: {sem_evidencia} de {dados['obj02']['nao_conformidades']} não conformidades sem evidência (meta 0)")
        o3 = dados["obj03a"]
        self.stdout.write(
            f"OBJ03 (a): {o3['auditorias_medidas']} auditoria(s) medida(s); "
            f"mediana {o3['mediana_s']} s; máximo {o3['maximo_s']} s (meta ≤ 60 s)"
        )
