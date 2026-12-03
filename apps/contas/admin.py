from django.contrib import admin

from .models import Cadastro, Orgao, PerfilUsuario, TentativaLogin


@admin.register(Cadastro)
class CadastroAdmin(admin.ModelAdmin):
    list_display = ("usuario", "orgao", "perfil_solicitado", "situacao", "solicitado_em", "analisado_por")
    list_filter = ("situacao", "perfil_solicitado", "orgao")


@admin.register(TentativaLogin)
class TentativaLoginAdmin(admin.ModelAdmin):
    list_display = ("identificador", "falhas", "ultima_falha")


@admin.register(Orgao)
class OrgaoAdmin(admin.ModelAdmin):
    list_display = ("nome", "sigla", "ativo", "criado_em")
    search_fields = ("nome", "sigla")


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ("usuario", "orgao")
    list_filter = ("orgao",)
    search_fields = ("usuario__username",)
