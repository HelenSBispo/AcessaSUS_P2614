# Medições (P1 v1.1, §4.2.1; RNF003; QS-05, QS-08, QS-09)

O tempo de cada emissão de relatório é gravado em `Relatorio.duracao_ms` (e `Relatorio.reutilizado`) e no log `acessasus.relatorios`.

## Ensaio de carga do P4 (28/11/2026)

Script: [`carga_rnf003.py`](carga_rnf003.py). Ambiente: Gunicorn com 3 workers síncronos, PostgreSQL 16.15, `DEBUG=0`, dados do `seed_demo`, máquina Linux com 2 vCPUs, cliente na mesma máquina. Mesma máquina e mesmo script para as duas versões.

| Cenário (RNF003: p95 ≤ 3 s) | P3 (v0.3.0) | P4 (v1.0.0) |
|---|---|---|
| Checklist, 200 GET, concorrência 50 | p95 0,68 s | p95 0,71 s |
| Consulta, 200 GET, concorrência 50 | p95 0,76 s | p95 0,90 s |
| PDF, 50 exportações simultâneas, documento ainda não gerado | p95 10,09 s | **p95 1,43 s** |
| PDF, 50 exportações simultâneas, documento já gerado | p95 10,29 s | **p95 0,38 s** |
| 6 logins errados distribuídos entre os workers (QS-09) | 6 de 6 sem bloqueio | **6ª bloqueada** |

Arquivos: [`carga_p3_baseline_postgresql.json`](carga_p3_baseline_postgresql.json) e [`carga_p4_postgresql.json`](carga_p4_postgresql.json). A consulta ficou um pouco mais lenta no P4 porque passou a mostrar contagem por severidade e miniaturas; continua dentro do limite.

Limitação: o cliente de carga roda na mesma máquina do servidor (2 vCPUs disputadas); os números servem para comparar versões, não para prever produção.

## Objetivos do projeto (OBJ01 a, OBJ02, OBJ03 a)

`python manage.py medir_objetivos` calcula os indicadores direto do banco. Execução em 28/11/2026 sobre os dados sintéticos do `seed_demo` (2 auditorias concluídas pela equipe, sem usuários externos):

| Indicador | Meta (P1 §4.2.1) | Resultado |
|---|---|---|
| OBJ01 (a) auditorias concluídas sem pendências | 100% (mín. 3 de validação) | 2 de 2 (faltam auditorias de validação com auditores) |
| OBJ02 não conformidades sem evidência | 0 | 0 de 4 (garantido também pelos testes de RN02) |
| OBJ03 (a) conclusão → relatório disponível | ≤ 60 s | 0,85 s (1 auditoria concluída pela tela) |

## Medições anteriores

- [`medicoes_ra01_ra02_guilherme.json`](medicoes_ra01_ra02_guilherme.json) — observação local complementar do P3 (SQLite, WSL).
