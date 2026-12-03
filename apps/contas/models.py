"""Cadastro de usuários (RF007) e controle de tentativas de login (RNF007, RA-02)."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone


class Orgao(models.Model):
    """Órgão ou secretaria que usa a plataforma. Cada órgão só vê os próprios projetos e auditorias (ADR-09)."""

    nome = models.CharField(max_length=150, unique=True)
    sigla = models.CharField(max_length=30, blank=True)
    ativo = models.BooleanField(default=True, help_text="Órgãos inativos não aparecem no autocadastro.")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "órgão"
        verbose_name_plural = "órgãos"

    def __str__(self) -> str:
        return f"{self.nome} ({self.sigla})" if self.sigla else self.nome


class PerfilUsuario(models.Model):
    """Dados do usuário específicos do AcessaSUS (vínculo com o órgão)."""

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil_acessasus")
    orgao = models.ForeignKey(Orgao, on_delete=models.PROTECT, null=True, blank=True, related_name="membros")

    class Meta:
        verbose_name = "perfil do usuário"
        verbose_name_plural = "perfis dos usuários"

    def __str__(self) -> str:
        return f"{self.usuario} — {self.orgao or 'sem órgão'}"


class Cadastro(models.Model):
    """Solicitação de acesso criada pelo autocadastro e analisada pelo Gestor de TI (RF007).

    Guarda apenas o mínimo necessário (LGPD): o nome e o e-mail ficam no usuário;
    aqui ficam o perfil solicitado e a trilha de quem aprovou ou recusou.
    """

    PENDENTE, APROVADO, RECUSADO = "PENDENTE", "APROVADO", "RECUSADO"
    SITUACOES = [(PENDENTE, "Aguardando aprovação"), (APROVADO, "Aprovado"), (RECUSADO, "Recusado")]

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cadastro")
    perfil_solicitado = models.CharField("perfil solicitado", max_length=30)
    instituicao = models.CharField("instituição ou equipe", max_length=150, blank=True)
    orgao = models.ForeignKey(Orgao, on_delete=models.PROTECT, null=True, blank=True, related_name="cadastros", verbose_name="órgão")
    situacao = models.CharField(max_length=10, choices=SITUACOES, default=PENDENTE)
    solicitado_em = models.DateTimeField(auto_now_add=True)
    analisado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="cadastros_analisados"
    )
    analisado_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-solicitado_em"]
        verbose_name = "cadastro de usuário"
        verbose_name_plural = "cadastros de usuários"

    def __str__(self) -> str:
        return f"{self.usuario.email} — {self.get_situacao_display()}"

    @property
    def pendente(self) -> bool:
        return self.situacao == self.PENDENTE


class TentativaLogin(models.Model):
    """Contador de falhas de login persistido no banco.

    Substitui o cache em memória local do P3 (DT-01): o estado passa a ser
    compartilhado por todos os processos do Gunicorn, então o bloqueio vale
    na 5ª falha independentemente de qual worker atende a requisição (RA-02).
    """

    identificador = models.CharField(max_length=254, unique=True)
    falhas = models.PositiveSmallIntegerField(default=0)
    ultima_falha = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "tentativa de login"
        verbose_name_plural = "tentativas de login"

    def __str__(self) -> str:
        return f"{self.identificador}: {self.falhas} falha(s)"

    @staticmethod
    def normalizar(identificador: str) -> str:
        return (identificador or "").strip().lower()[:254]

    @classmethod
    def _janela(cls) -> timedelta:
        return timedelta(seconds=settings.LOGIN_BLOQUEIO_SEGUNDOS)

    @classmethod
    def esta_bloqueado(cls, identificador: str, limite: int | None = None) -> bool:
        """True se houve `limite` falhas (padrão: LOGIN_MAX_TENTATIVAS) dentro da janela de bloqueio."""
        limite = limite or settings.LOGIN_MAX_TENTATIVAS
        registro = cls.objects.filter(identificador=cls.normalizar(identificador)).first()
        if not registro or registro.falhas < limite or not registro.ultima_falha:
            return False
        return timezone.now() - registro.ultima_falha < cls._janela()

    @classmethod
    def registrar_falha(cls, identificador: str) -> int:
        """Incrementa o contador de forma atômica e devolve o total de falhas na janela."""
        chave = cls.normalizar(identificador)
        agora = timezone.now()
        with transaction.atomic():
            registro, _ = cls.objects.select_for_update().get_or_create(identificador=chave)
            if registro.ultima_falha and agora - registro.ultima_falha >= cls._janela():
                registro.falhas = 0  # janela expirada: recomeça a contagem
            registro.falhas += 1
            registro.ultima_falha = agora
            registro.save(update_fields=["falhas", "ultima_falha"])
        return registro.falhas

    @classmethod
    def limpar(cls, identificador: str) -> None:
        cls.objects.filter(identificador=cls.normalizar(identificador)).delete()


class AceiteTermo(models.Model):
    """Registro de que o usuário aceitou uma versão do termo de uso e da política de privacidade (LGPD art. 8º)."""

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="aceites_termo")
    versao = models.CharField(max_length=20)
    aceito_em = models.DateTimeField(auto_now_add=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-aceito_em"]
        constraints = [models.UniqueConstraint(fields=["usuario", "versao"], name="aceite_unico_por_versao")]
        verbose_name = "aceite do termo de uso"
        verbose_name_plural = "aceites do termo de uso"

    def __str__(self) -> str:
        return f"{self.usuario} aceitou a versão {self.versao} em {self.aceito_em:%d/%m/%Y}"


class DoisFatores(models.Model):
    """Verificação em duas etapas por TOTP (RFC 6238), compatível com qualquer aplicativo autenticador."""

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="dois_fatores")
    segredo = models.CharField(max_length=64)
    ativo = models.BooleanField(default=False)
    confirmado_em = models.DateTimeField(null=True, blank=True)
    ultimo_passo = models.BigIntegerField(default=0, help_text="Último intervalo de 30 s aceito (impede reutilizar o código).")
    codigos_recuperacao = models.JSONField(default=list, blank=True, help_text="Hashes SHA-256 dos códigos ainda não usados.")

    class Meta:
        verbose_name = "verificação em duas etapas"
        verbose_name_plural = "verificações em duas etapas"

    def __str__(self) -> str:
        return f"2FA de {self.usuario} ({'ativa' if self.ativo else 'inativa'})"

    @property
    def codigos_restantes(self) -> int:
        return len(self.codigos_recuperacao)
