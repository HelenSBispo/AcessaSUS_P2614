"""Remove do disco o arquivo de uma evidência excluída (ADR-03, descarte em cascata).

A remoção só acontece depois do commit: se a transação for desfeita, o registro
volta e o arquivo continua no disco (consistência entre banco e volume, DT-06).
"""

from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import Signal, receiver

from .models import Evidencia


@receiver(post_delete, sender=Evidencia)
def remover_arquivo(sender, instance, **kwargs):
    if instance.arquivo:
        arquivo, nome = instance.arquivo, instance.arquivo.name
        transaction.on_commit(lambda: arquivo.storage.delete(nome))


# Eventos de domínio publicados por `auditorias` e consumidos por `relatorios` (P4).
# Mantêm a dependência entre os apps num só sentido (relatorios → auditorias).
auditoria_concluida = Signal()  # kwargs: auditoria, base_url
severidade_recalculada = Signal()  # kwargs: auditoria
