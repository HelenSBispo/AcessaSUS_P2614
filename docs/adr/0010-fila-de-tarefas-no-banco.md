# ADR-10 — Fila de tarefas no próprio PostgreSQL

- **Status:** Aceita — implementada na v2.0
- **Data:** 2026-12-02
- **Drivers/ASR:** RNF003 (desempenho), confiabilidade do envio de e-mail, verificação automática (ADR-12)

## Contexto

O envio de e-mail acontecia durante a requisição, com tempo limite de 20 s: um SMTP lento travava a tela e uma falha momentânea perdia a mensagem. A verificação automática (ADR-12) leva vários segundos e não pode rodar dentro de uma requisição do Gunicorn.

## Decisão

- App `tarefas`: tabela `Tarefa` (tipo, dados JSON, situação, tentativas, próxima execução, erro).
- Executores registrados com `@tarefa("nome")` em `<app>/tarefas.py`; enfileirados com `enfileirar(...)`.
- Worker `python manage.py processar_tarefas` (serviço `worker` do Docker Compose) reserva a próxima tarefa com `SELECT ... FOR UPDATE SKIP LOCKED` — vários workers podem rodar juntos.
- Falhas são repetidas com espera exponencial (1, 4, 16, 64 min…) até o limite; tarefas "executando" há mais de 15 min voltam para a fila (worker que caiu); concluídas são apagadas após 30 dias.
- `ACESSASUS_TAREFAS_EM_SEGUNDO_PLANO=0` (padrão no desenvolvimento) executa na hora, no próprio processo, para não exigir worker.
- `/saude/` informa pendências e atraso da fila.

## Alternativas consideradas

Celery + Redis (padrão de mercado, mas acrescenta dois serviços à operação de uma equipe pequena); django-q2/huey (dependências a mais para o mesmo resultado); threads no processo web (perdem tarefas quando o Gunicorn reinicia).

## Consequências

(+) Nenhum serviço novo de infraestrutura; tarefas sobrevivem a reinícios e são consultáveis no admin. (+) E-mail com novas tentativas automáticas. (−) Não indicada para milhares de tarefas por segundo — muito acima da demanda do AcessaSUS. (−) Latência de até 2 s (intervalo de consulta do worker).
