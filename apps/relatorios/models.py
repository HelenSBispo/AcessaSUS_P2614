from django.conf import settings
from django.db import models

from apps.auditorias.models import Auditoria

FORMATOS = [("PDF", "PDF"), ("HTML", "HTML")]


class Relatorio(models.Model):
    """Registro de emissão de relatório (DM-08). Só é criado após geração bem-sucedida."""

    PDF, HTML = "PDF", "HTML"
    FORMATOS = FORMATOS

    auditoria = models.ForeignKey(Auditoria, on_delete=models.CASCADE, related_name="relatorios")
    formato = models.CharField(max_length=4, choices=FORMATOS)
    gerado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    data_geracao = models.DateTimeField(auto_now_add=True)
    duracao_ms = models.PositiveIntegerField(default=0, help_text="Tempo de atendimento da exportação (medição do RNF003).")
    reutilizado = models.BooleanField(default=False, help_text="Documento servido a partir do arquivo já gerado (ADR-05 revisado).")

    class Meta:
        ordering = ["-data_geracao"]

    def __str__(self) -> str:
        return f"Relatório {self.formato} da auditoria #{self.auditoria_id} em {self.data_geracao:%d/%m/%Y %H:%M}"


def caminho_documento(instancia, nome_arquivo: str) -> str:
    return f"relatorios/auditoria-{instancia.auditoria_id}/{nome_arquivo}"


class DocumentoRelatorio(models.Model):
    """Arquivo do relatório de uma auditoria concluída, gerado uma única vez (RA-01, ADR-05 revisado).

    Como a auditoria concluída não pode mais ser alterada (RN06), o conteúdo do
    relatório é imutável e pode ser reutilizado em todas as exportações seguintes.
    """

    auditoria = models.ForeignKey(Auditoria, on_delete=models.CASCADE, related_name="documentos")
    formato = models.CharField(max_length=4, choices=FORMATOS)
    arquivo = models.FileField(upload_to=caminho_documento)
    tamanho_bytes = models.PositiveIntegerField(default=0)
    gerado_em = models.DateTimeField(auto_now_add=True)
    duracao_geracao_ms = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["auditoria", "formato"], name="documento_unico_por_formato")]
        verbose_name = "documento de relatório"
        verbose_name_plural = "documentos de relatório"

    def __str__(self) -> str:
        return f"{self.formato} da auditoria #{self.auditoria_id}"
