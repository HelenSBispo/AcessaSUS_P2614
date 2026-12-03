"""Fila de tarefas no próprio banco (ADR-10): sem Redis/Celery, compartilhada por todos os processos."""

from django.db import models
from django.utils import timezone


class Tarefa(models.Model):
    PENDENTE, EXECUTANDO, CONCLUIDA, FALHOU = "PENDENTE", "EXECUTANDO", "CONCLUIDA", "FALHOU"
    SITUACOES = [(PENDENTE, "Pendente"), (EXECUTANDO, "Executando"), (CONCLUIDA, "Concluída"), (FALHOU, "Falhou")]

    tipo = models.CharField(max_length=80)
    dados = models.JSONField(default=dict, blank=True)
    situacao = models.CharField(max_length=12, choices=SITUACOES, default=PENDENTE)
    tentativas = models.PositiveSmallIntegerField(default=0)
    max_tentativas = models.PositiveSmallIntegerField(default=5)
    executar_apos = models.DateTimeField(default=timezone.now)
    iniciada_em = models.DateTimeField(null=True, blank=True)
    concluida_em = models.DateTimeField(null=True, blank=True)
    erro = models.TextField(blank=True)
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["executar_apos", "pk"]
        indexes = [models.Index(fields=["situacao", "executar_apos"], name="tarefa_fila_idx")]
        verbose_name = "tarefa"
        verbose_name_plural = "tarefas"

    def __str__(self) -> str:
        return f"#{self.pk} {self.tipo} ({self.get_situacao_display()})"
