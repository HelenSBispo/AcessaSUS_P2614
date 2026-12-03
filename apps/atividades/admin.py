from django.contrib import admin

from .models import RegistroAtividade


@admin.register(RegistroAtividade)
class RegistroAtividadeAdmin(admin.ModelAdmin):
    list_display = ("momento", "usuario_rotulo", "orgao", "acao", "descricao", "ip")
    list_filter = ("acao", "orgao")
    search_fields = ("usuario_rotulo", "descricao")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
