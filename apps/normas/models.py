from django.db import models


class CriterioNormativo(models.Model):
    """Pergunta de verificação redigida pela equipe e fundamentada em normas (RN01)."""

    PRINCIPIOS = [
        ("PERCEPTIVEL", "Perceptível"),
        ("OPERAVEL", "Operável"),
        ("COMPREENSIVEL", "Compreensível"),
        ("ROBUSTO", "Robusto"),
    ]

    codigo = models.CharField(max_length=10, help_text="Único dentro de cada versão do checklist, por exemplo 1.4.3.")
    titulo = models.CharField(max_length=200)
    orientacao_verificacao = models.TextField("orientação de verificação")
    principio = models.CharField(max_length=20, choices=PRINCIPIOS)
    referencias_normativas = models.CharField("referências normativas", max_length=200)
    nivel_exigido = models.CharField("nível WCAG", max_length=3)
    ordem = models.PositiveIntegerField(default=0, help_text="Posição na lista (1.4.10 vem depois de 1.4.2).")

    class Meta:
        ordering = ["ordem", "codigo"]
        verbose_name = "critério normativo"
        verbose_name_plural = "critérios normativos"

    def __str__(self) -> str:
        return f"{self.codigo} — {self.titulo}"

    def obter_detalhes_diretriz(self) -> str:
        return f"{self.referencias_normativas} (nível {self.nivel_exigido})"

    @staticmethod
    def ordem_do_codigo(codigo: str) -> int:
        """Ordem natural: 1.4.10 → 10410; C07 → 7. Códigos fora do padrão vão para o fim."""
        import re

        partes = [int(n) for n in re.findall(r"\d+", codigo)][:3]
        if not partes:
            return 999999
        while len(partes) < 3:
            partes.insert(0, 0)
        return partes[0] * 10000 + partes[1] * 100 + partes[2]

    def codigos_wcag(self) -> set[str]:
        """Critérios de sucesso WCAG (ex.: {"1.4.3"}) citados no código ou nas referências."""
        import re

        texto = f"{self.codigo} {self.referencias_normativas}"
        return set(re.findall(r"(?<![\d.])[1-4]\.\d{1,2}\.\d{1,2}(?![\d.])", texto))


class BaseNormativa(models.Model):
    """Versão do checklist aplicada em uma auditoria (DM-03)."""

    nome = models.CharField(max_length=150)
    versao = models.CharField(max_length=20)
    data_publicacao = models.DateField()
    vigente = models.BooleanField(default=False, help_text="Versão sugerida ao iniciar uma auditoria (só uma por vez).")
    publicada = models.BooleanField(default=True, help_text="Rascunhos podem ser editados, mas não usados em auditorias.")
    descricao = models.TextField("descrição", blank=True, help_text="O que mudou nesta versão.")
    origem = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True, related_name="derivadas")
    criterios = models.ManyToManyField(CriterioNormativo, related_name="bases")

    class Meta:
        ordering = ["-vigente", "-data_publicacao"]
        verbose_name = "base normativa (versão do checklist)"
        verbose_name_plural = "bases normativas (versões do checklist)"

    def __str__(self) -> str:
        return f"{self.nome} v{self.versao}"

    def listar_criterios(self):
        return self.criterios.all()

    @property
    def rascunho(self) -> bool:
        return not self.publicada

    @property
    def em_uso(self) -> bool:
        return self.auditorias.exists()
