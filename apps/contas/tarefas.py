"""Executores da fila ligados a contas (envio de e-mail com novas tentativas)."""

from django.core.mail import EmailMultiAlternatives

from apps.tarefas.fila import tarefa


@tarefa("email.enviar")
def enviar_email_da_fila(dados: dict) -> None:
    mensagem = EmailMultiAlternatives(dados["assunto"], dados["corpo"], dados["remetente"], dados["destinatarios"])
    if dados.get("html"):
        mensagem.attach_alternative(dados["html"], "text/html")
    mensagem.send()  # exceção → a fila tenta de novo mais tarde
