from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from .validacao import validar_url_sem_dado_pessoal


class Projeto(models.Model):
    nome = models.CharField("nome do projeto", max_length=150)
    esfera_orgao = models.CharField("área ou esfera responsável", max_length=150)
    url_base = models.URLField("URL base", validators=[validar_url_sem_dado_pessoal])
    descricao = models.TextField("descrição", blank=True)
    orgao = models.ForeignKey("contas.Orgao", on_delete=models.PROTECT, related_name="projetos", verbose_name="órgão")
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="projetos")
    data_criacao = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self) -> str:
        return self.nome

    def adicionar_pagina(self, nome_rota: str, url: str) -> "Pagina":
        """Cria a página após validar URL e duplicidade (MOD-01, SD-01)."""
        validar_url_sem_dado_pessoal(url)
        if self.paginas.filter(url=url).exists():
            raise ValidationError("Esta URL já está cadastrada neste projeto.", code="duplicada")
        return self.paginas.create(nome_rota=nome_rota, url=url)

    def listar_paginas_mapeadas(self):
        return self.paginas.all()

    @property
    def pode_ser_removido(self) -> bool:
        return not self.auditorias.exists()


class Pagina(models.Model):
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="paginas")
    nome_rota = models.CharField("nome da rota", max_length=120)
    url = models.URLField("URL", validators=[validar_url_sem_dado_pessoal])

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["projeto", "url"], name="pagina_url_unica_por_projeto")]

    def __str__(self) -> str:
        return f"{self.nome_rota} ({self.url})"

    @property
    def em_uso(self) -> bool:
        """Página já incluída em alguma auditoria: não pode ser removida (preserva o histórico)."""
        return self.auditorias.exists()

    def atualizar(self, nome_rota: str, url: str) -> None:
        validar_url_sem_dado_pessoal(url)
        if self.projeto.paginas.filter(url=url).exclude(pk=self.pk).exists():
            raise ValidationError("Esta URL já está cadastrada neste projeto.", code="duplicada")
        if self.em_uso and url != self.url:
            raise ValidationError("A URL não pode mudar depois que a página entrou em uma auditoria. Cadastre uma nova página.")
        self.nome_rota, self.url = nome_rota, url
        self.save(update_fields=["nome_rota", "url"])
