from django.contrib import admin

from .models import DocumentoRelatorio, Relatorio


@admin.register(Relatorio)
class RelatorioAdmin(admin.ModelAdmin):
    list_display = ("auditoria", "formato", "gerado_por", "data_geracao", "duracao_ms", "reutilizado")


@admin.register(DocumentoRelatorio)
class DocumentoRelatorioAdmin(admin.ModelAdmin):
    list_display = ("auditoria", "formato", "tamanho_bytes", "duracao_geracao_ms", "gerado_em")
