"""Executores da fila ligados a auditorias."""

from apps.tarefas.fila import tarefa


@tarefa("verificacao.executar")
def executar_verificacao(dados: dict) -> None:
    from . import verificacao
    from .models import VerificacaoAutomatica

    registro = VerificacaoAutomatica.objects.select_related("pagina").filter(pk=dados["id"]).first()
    if registro is not None and registro.em_andamento:
        verificacao.executar(registro)
