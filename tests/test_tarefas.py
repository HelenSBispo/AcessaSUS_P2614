"""ADR-10 — fila de tarefas no banco, e-mail em segundo plano, health check e log JSON."""

import json
import logging
import smtplib
from datetime import timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from apps.contas.email import enviar_email
from apps.tarefas import fila
from apps.tarefas.models import Tarefa

CHAMADAS = []


@fila.tarefa("teste.ok")
def _ok(dados):
    CHAMADAS.append(dados)


@fila.tarefa("teste.falha")
def _falha(dados):
    raise RuntimeError("quebrou")


@pytest.fixture(autouse=True)
def _limpar():
    CHAMADAS.clear()


def test_modo_imediato_executa_na_hora(db):
    t = fila.enfileirar("teste.ok", {"x": 1})
    assert t.situacao == Tarefa.CONCLUIDA and CHAMADAS == [{"x": 1}]


def test_tarefa_desconhecida_e_recusada(db):
    with pytest.raises(ValueError):
        fila.enfileirar("nao.existe")


def test_segundo_plano_espera_o_worker(db, settings):
    settings.TAREFAS_EM_SEGUNDO_PLANO = True
    t = fila.enfileirar("teste.ok", {"y": 2})
    assert t.situacao == Tarefa.PENDENTE and CHAMADAS == []
    call_command("processar_tarefas", uma_vez=True)
    t.refresh_from_db()
    assert t.situacao == Tarefa.CONCLUIDA and CHAMADAS == [{"y": 2}]


def test_falha_reagenda_com_espera_crescente_e_desiste(db, settings):
    settings.TAREFAS_EM_SEGUNDO_PLANO = True
    t = fila.enfileirar("teste.falha", max_tentativas=3)
    assert fila.executar_proxima() is False
    t.refresh_from_db()
    assert t.situacao == Tarefa.PENDENTE and t.tentativas == 1 and "quebrou" in t.erro
    assert t.executar_apos > timezone.now() + timedelta(seconds=50)
    assert fila.executar_proxima() is None  # ainda não venceu
    for _ in range(2):
        Tarefa.objects.filter(pk=t.pk).update(executar_apos=timezone.now())
        fila.executar_proxima()
    t.refresh_from_db()
    assert t.situacao == Tarefa.FALHOU and t.tentativas == 3


@pytest.mark.parametrize("tentativas, minutos", [(1, 1), (2, 4), (3, 16), (4, 64)])
def test_espera_exponencial(tentativas, minutos):
    assert fila.espera(tentativas) == timedelta(minutes=minutos)


def test_tarefa_agendada_para_depois(db):
    t = fila.enfileirar("teste.ok", atraso_segundos=60)
    assert t.situacao == Tarefa.PENDENTE and fila.executar_proxima() is None


def test_recupera_tarefa_travada(db):
    t = Tarefa.objects.create(tipo="teste.ok", situacao=Tarefa.EXECUTANDO, iniciada_em=timezone.now() - timedelta(hours=1))
    assert fila.recuperar_travadas() == 1
    t.refresh_from_db()
    assert t.situacao == Tarefa.PENDENTE


def test_limpa_concluidas_antigas(db):
    Tarefa.objects.create(tipo="teste.ok", situacao=Tarefa.CONCLUIDA, concluida_em=timezone.now() - timedelta(days=40))
    Tarefa.objects.create(tipo="teste.ok", situacao=Tarefa.CONCLUIDA, concluida_em=timezone.now())
    assert fila.limpar_antigas(30) == 1 and Tarefa.objects.count() == 1


def test_executor_ausente_falha_sem_repetir(db, settings):
    settings.TAREFAS_EM_SEGUNDO_PLANO = True
    t = Tarefa.objects.create(tipo="sumiu")
    fila.executar_proxima()
    t.refresh_from_db()
    assert t.situacao == Tarefa.FALHOU


# ------------------------------------------------------------------ e-mail pela fila


def test_email_em_segundo_plano_vai_para_a_fila(db, settings):
    settings.TAREFAS_EM_SEGUNDO_PLANO = True
    assert enviar_email(
        assunto="Olá", destinatarios=["a@exemplo.org"], template_texto="contas/email/teste.txt", template_html="contas/email/teste.html"
    )
    assert mail.outbox == []
    t = Tarefa.objects.get(tipo="email.enviar")
    assert t.dados["destinatarios"] == ["a@exemplo.org"] and t.dados["html"]
    fila.executar_proxima()
    assert len(mail.outbox) == 1 and mail.outbox[0].alternatives


def test_email_com_falha_e_repetido_pela_fila(db, settings, monkeypatch):
    settings.TAREFAS_EM_SEGUNDO_PLANO = True
    enviar_email(assunto="x", destinatarios=["a@exemplo.org"], template_texto="contas/email/teste.txt")
    monkeypatch.setattr(
        "django.core.mail.EmailMultiAlternatives.send", lambda *a, **k: (_ for _ in ()).throw(smtplib.SMTPServerDisconnected("x"))
    )
    fila.executar_proxima()
    t = Tarefa.objects.get()
    assert t.situacao == Tarefa.PENDENTE and "SMTPServerDisconnected" in t.erro


def test_recuperacao_de_senha_em_segundo_plano(client, auditor, settings):
    settings.TAREFAS_EM_SEGUNDO_PLANO = True
    client.post(reverse("password_reset"), {"email": auditor.email})
    assert mail.outbox == [] and Tarefa.objects.filter(tipo="email.enviar").count() == 1
    call_command("processar_tarefas", uma_vez=True)
    assert len(mail.outbox) == 1 and "/recuperar-senha/" in mail.outbox[0].body


# ------------------------------------------------------------------ saúde e logs


def test_saude_informa_a_fila(client, db, settings):
    settings.TAREFAS_EM_SEGUNDO_PLANO = True
    Tarefa.objects.create(tipo="teste.ok", executar_apos=timezone.now() - timedelta(minutes=20))
    corpo = client.get(reverse("saude")).json()
    assert corpo["status"] == "ok" and corpo["fila"]["modo"] == "segundo_plano"
    assert corpo["fila"]["pendentes"] == 1 and corpo["fila"]["situacao"] == "atrasada"


def test_formatador_json():
    from config.logs import FormatadorJSON

    registro = logging.LogRecord("acessasus.teste", logging.INFO, __file__, 1, "olá %s", ("mundo",), None)
    registro.auditoria = 7
    evento = json.loads(FormatadorJSON().format(registro))
    assert evento["mensagem"] == "olá mundo" and evento["nivel"] == "INFO" and evento["auditoria"] == 7


def test_worker_nao_fecha_conexao_dentro_de_transacao(db, settings, monkeypatch):
    """No PostgreSQL, fechar a conexão dentro da transação do teste quebrava as consultas seguintes (CI)."""
    from apps.tarefas.management.commands import processar_tarefas

    chamadas = []
    monkeypatch.setattr(processar_tarefas, "close_old_connections", lambda: chamadas.append(1))
    settings.TAREFAS_EM_SEGUNDO_PLANO = True
    fila.enfileirar("teste.ok", {"z": 3})
    call_command("processar_tarefas", uma_vez=True)
    assert chamadas == [] and Tarefa.objects.get().situacao == Tarefa.CONCLUIDA


def test_worker_fecha_conexoes_velhas_fora_de_transacao(monkeypatch):
    from apps.tarefas.management.commands import processar_tarefas

    chamadas = []
    monkeypatch.setattr(processar_tarefas, "close_old_connections", lambda: chamadas.append(1))
    monkeypatch.setattr(processar_tarefas.fila, "executar_proxima", lambda: None)
    monkeypatch.setattr(processar_tarefas.fila, "recuperar_travadas", lambda: 0)
    call_command("processar_tarefas", uma_vez=True)
    assert chamadas == [1]
