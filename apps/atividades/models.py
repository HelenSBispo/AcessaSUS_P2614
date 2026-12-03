"""Trilha de atividades: quem fez o quê, quando e de onde (consultável pelo Gestor de TI do órgão)."""

from django.conf import settings
from django.db import models

ACOES = {
    "login": "Entrou no sistema",
    "login_falhou": "Tentativa de login recusada",
    "logout": "Saiu do sistema",
    "login_2fa": "Confirmou o código de verificação",
    "senha_alterada": "Alterou a própria senha",
    "senha_redefinida": "Redefiniu a senha por e-mail",
    "cadastro_solicitado": "Pediu acesso (autocadastro)",
    "cadastro_aprovado": "Aprovou cadastro",
    "cadastro_recusado": "Recusou cadastro",
    "usuario_alterado": "Alterou perfil ou situação de usuário",
    "link_redefinicao_enviado": "Enviou link de redefinição de senha",
    "dois_fatores_ativada": "Ativou a verificação em duas etapas",
    "dois_fatores_desativada": "Desativou a verificação em duas etapas",
    "dois_fatores_redefinida": "Redefiniu a verificação em duas etapas de outro usuário",
    "orgao_salvo": "Cadastrou ou alterou órgão",
    "projeto_criado": "Cadastrou projeto",
    "projeto_editado": "Editou projeto",
    "projeto_removido": "Removeu projeto",
    "pagina_adicionada": "Adicionou página",
    "pagina_editada": "Editou página",
    "pagina_removida": "Removeu página",
    "auditoria_iniciada": "Iniciou auditoria",
    "reauditoria_iniciada": "Iniciou reauditoria",
    "avaliacao_registrada": "Registrou avaliação de critério",
    "evidencia_removida": "Removeu evidência",
    "auditoria_concluida": "Concluiu auditoria",
    "coautor_alterado": "Alterou coautores",
    "verificacao_solicitada": "Solicitou verificação automática",
    "correcao_atualizada": "Atualizou plano de correção",
    "relatorio_exportado": "Exportou relatório",
    "planilha_exportada": "Exportou planilha",
    "checklist_alterado": "Alterou versão do checklist",
    "termo_aceito": "Aceitou o termo de uso",
    "dados_alterados": "Alterou os próprios dados",
    "email_alterado": "Confirmou novo e-mail",
    "dados_exportados": "Baixou os próprios dados (LGPD)",
    "conta_excluida": "Excluiu a própria conta (LGPD)",
}


class RegistroAtividade(models.Model):
    momento = models.DateTimeField(auto_now_add=True, db_index=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    usuario_rotulo = models.CharField("usuário", max_length=254, blank=True, help_text="E-mail no momento da ação.")
    orgao = models.ForeignKey("contas.Orgao", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    acao = models.CharField(max_length=40, db_index=True)
    descricao = models.CharField("descrição", max_length=300, blank=True)
    objeto_tipo = models.CharField(max_length=40, blank=True)
    objeto_id = models.PositiveIntegerField(null=True, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-momento", "-pk"]
        verbose_name = "registro de atividade"
        verbose_name_plural = "trilha de atividades"

    def __str__(self) -> str:
        return f"{self.momento:%d/%m/%Y %H:%M} {self.usuario_rotulo} {self.acao}"

    @property
    def acao_rotulo(self) -> str:
        return ACOES.get(self.acao, self.acao)
