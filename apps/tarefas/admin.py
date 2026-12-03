from django.contrib import admin
from django.utils import timezone

from .models import Tarefa


@admin.register(Tarefa)
class TarefaAdmin(admin.ModelAdmin):
    list_display = ("pk", "tipo", "situacao", "tentativas", "executar_apos", "concluida_em")
    list_filter = ("situacao", "tipo")
    readonly_fields = ("criada_em", "iniciada_em", "concluida_em")
    actions = ["reenfileirar"]

    @admin.action(description="Executar novamente")
    def reenfileirar(self, request, queryset):
        n = queryset.exclude(situacao=Tarefa.EXECUTANDO).update(
            situacao=Tarefa.PENDENTE, executar_apos=timezone.now(), tentativas=0, erro=""
        )
        self.message_user(request, f"{n} tarefa(s) de volta à fila.")
