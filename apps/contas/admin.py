from django.contrib import admin

from .models import Cadastro, TentativaLogin


@admin.register(Cadastro)
class CadastroAdmin(admin.ModelAdmin):
    list_display = ("usuario", "perfil_solicitado", "situacao", "solicitado_em", "analisado_por")
    list_filter = ("situacao", "perfil_solicitado")


@admin.register(TentativaLogin)
class TentativaLoginAdmin(admin.ModelAdmin):
    list_display = ("identificador", "falhas", "ultima_falha")
