"""API da fila de tarefas.

- `@tarefa("nome")` registra a função executora (em <app>/tarefas.py).
- `enfileirar("nome", {...})` agenda a execução. Com ACESSASUS_TAREFAS_EM_SEGUNDO_PLANO=0 (padrão no
  desenvolvimento) a tarefa roda na hora, no próprio processo; com 1, quem executa é o comando
  `python manage.py processar_tarefas` (serviço `worker` do Docker), com novas tentativas automáticas.
- Falhas são repetidas com espera crescente (1, 4, 16, 64 min...) até `max_tentativas`.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import Tarefa

logger = logging.getLogger("acessasus.tarefas")
EXECUTORES: dict[str, Callable[[dict], object]] = {}
TRAVADA_APOS = timedelta(minutes=15)  # tarefa "executando" há mais tempo que isso: o processo caiu


def tarefa(nome: str):
    def registrar(funcao):
        EXECUTORES[nome] = funcao
        return funcao

    return registrar


def em_segundo_plano() -> bool:
    return bool(getattr(settings, "TAREFAS_EM_SEGUNDO_PLANO", False))


def enfileirar(tipo: str, dados: dict | None = None, *, atraso_segundos: int = 0, max_tentativas: int = 5) -> Tarefa:
    if tipo not in EXECUTORES:
        raise ValueError(f"Tarefa desconhecida: {tipo}")
    registro = Tarefa.objects.create(
        tipo=tipo,
        dados=dados or {},
        max_tentativas=max_tentativas,
        executar_apos=timezone.now() + timedelta(seconds=atraso_segundos),
    )
    if not em_segundo_plano() and not atraso_segundos:
        executar(registro.pk)
        registro.refresh_from_db()
    return registro


def espera(tentativas: int) -> timedelta:
    return timedelta(minutes=4 ** max(tentativas - 1, 0))


def _reservar(pk: int | None = None) -> Tarefa | None:
    """Marca a próxima tarefa como em execução. SKIP LOCKED evita que dois workers peguem a mesma."""
    with transaction.atomic():
        qs = Tarefa.objects.select_for_update(skip_locked=True)
        if pk is not None:
            registro = qs.filter(pk=pk, situacao=Tarefa.PENDENTE).first()
        else:
            registro = qs.filter(situacao=Tarefa.PENDENTE, executar_apos__lte=timezone.now()).order_by("executar_apos", "pk").first()
        if registro is None:
            return None
        registro.situacao = Tarefa.EXECUTANDO
        registro.tentativas += 1
        registro.iniciada_em = timezone.now()
        registro.save(update_fields=["situacao", "tentativas", "iniciada_em"])
        return registro


def _executar_reservada(registro: Tarefa) -> bool:
    executor = EXECUTORES.get(registro.tipo)
    try:
        if executor is None:
            raise LookupError(f"Nenhum executor registrado para {registro.tipo}")
        executor(registro.dados)
    except Exception as erro:  # a fila nunca derruba o processo
        registro.erro = f"{erro.__class__.__name__}: {erro}"[:2000]
        if registro.tentativas >= registro.max_tentativas or executor is None:
            registro.situacao = Tarefa.FALHOU
            registro.concluida_em = timezone.now()
            logger.error("tarefa falhou definitivamente id=%s tipo=%s erro=%s", registro.pk, registro.tipo, registro.erro)
        else:
            registro.situacao = Tarefa.PENDENTE
            registro.executar_apos = timezone.now() + espera(registro.tentativas)
            logger.warning(
                "tarefa falhou id=%s tipo=%s tentativa=%s nova_tentativa=%s",
                registro.pk,
                registro.tipo,
                registro.tentativas,
                registro.executar_apos,
            )
        registro.save(update_fields=["situacao", "erro", "executar_apos", "concluida_em"])
        return False
    registro.situacao = Tarefa.CONCLUIDA
    registro.concluida_em = timezone.now()
    registro.erro = ""
    registro.save(update_fields=["situacao", "concluida_em", "erro"])
    return True


def executar(pk: int) -> bool:
    registro = _reservar(pk)
    return _executar_reservada(registro) if registro else False


def executar_proxima() -> bool | None:
    """Executa a próxima tarefa vencida. None = fila vazia."""
    registro = _reservar()
    if registro is None:
        return None
    return _executar_reservada(registro)


def recuperar_travadas() -> int:
    limite = timezone.now() - TRAVADA_APOS
    return Tarefa.objects.filter(situacao=Tarefa.EXECUTANDO, iniciada_em__lt=limite).update(situacao=Tarefa.PENDENTE)


def limpar_antigas(dias: int = 30) -> int:
    limite = timezone.now() - timedelta(days=dias)
    apagadas, _ = Tarefa.objects.filter(situacao=Tarefa.CONCLUIDA, concluida_em__lt=limite).delete()
    return apagadas


def estado_da_fila() -> dict:
    agora = timezone.now()
    pendentes = Tarefa.objects.filter(situacao=Tarefa.PENDENTE)
    mais_antiga = pendentes.filter(executar_apos__lte=agora).order_by("executar_apos").values_list("executar_apos", flat=True).first()
    return {
        "pendentes": pendentes.count(),
        "falhas": Tarefa.objects.filter(situacao=Tarefa.FALHOU).count(),
        "atraso_segundos": int((agora - mais_antiga).total_seconds()) if mais_antiga else 0,
    }
