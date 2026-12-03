"""Worker da fila: `python manage.py processar_tarefas` (contínuo) ou `--uma-vez` (esvazia e sai)."""

import signal
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections, connection

from apps.tarefas import fila


class Command(BaseCommand):
    help = "Executa as tarefas em segundo plano (e-mails, verificação automática de acessibilidade)."

    def add_arguments(self, parser):
        parser.add_argument("--uma-vez", action="store_true", help="Processa as tarefas vencidas e encerra.")
        parser.add_argument("--intervalo", type=float, default=2.0, help="Segundos de espera quando a fila está vazia.")

    def handle(self, *args, uma_vez=False, intervalo=2.0, **opcoes):
        self._parar = False
        signal.signal(signal.SIGTERM, self._encerrar)
        signal.signal(signal.SIGINT, self._encerrar)
        recuperadas = fila.recuperar_travadas()
        if recuperadas:
            self.stdout.write(f"{recuperadas} tarefa(s) travada(s) voltaram para a fila.")
        ultima_limpeza = 0.0
        executadas = 0
        while not self._parar:
            if not connection.in_atomic_block:  # nunca fecha a conexão no meio de uma transação (ex.: testes)
                close_old_connections()
            resultado = fila.executar_proxima()
            if resultado is None:
                if uma_vez:
                    break
                if time.monotonic() - ultima_limpeza > 3600:
                    fila.limpar_antigas()
                    fila.recuperar_travadas()
                    from apps.atividades.registro import limpar_antigos

                    limpar_antigos()
                    ultima_limpeza = time.monotonic()
                time.sleep(intervalo)
                continue
            executadas += 1
        self.stdout.write(f"Worker encerrado. Tarefas processadas: {executadas}.")

    def _encerrar(self, *_):
        self._parar = True
