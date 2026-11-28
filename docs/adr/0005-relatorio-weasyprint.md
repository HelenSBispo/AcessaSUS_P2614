# ADR-05 — Relatório em template HTML único e PDF com WeasyPrint

- **Status:** Aceita — implementada; **revisada no P4** (documento gerado uma vez e reutilizado)
- **Data:** 2026-11-21 (revisão: 2026-11-28)
- **Drivers/ASR:** RF005, RNF003, RN06, ASR-05, QS-05, QS-08

## Contexto

HTML e PDF precisam ter o mesmo conteúdo e ordenação. No P3, o PDF era gerado a cada exportação, de forma síncrona; com 50 exportações simultâneas o p95 passou do limite do RNF003 (8,8 s no ensaio do P3; 10,3 s no reensaio de 28/11/2026 com PostgreSQL).

## Decisão

Template `relatorios/documento.html` gera o HTML; o PDF é produzido do mesmo HTML com WeasyPrint; a emissão (`Relatorio`) só é registrada após sucesso e guarda `duracao_ms`.

**Revisão P4 (RA-01):** como a auditoria concluída não pode mais ser alterada (RN06), o documento é imutável. Ele é gerado **uma vez** por auditoria e formato e gravado em `DocumentoRelatorio` (arquivo no volume de mídia). A geração acontece logo após a conclusão (aquecimento, sem bloquear a conclusão se falhar) ou na primeira exportação. Numa rajada de primeiras exportações, a linha da auditoria é travada (`SELECT … FOR UPDATE`) para que só um processo gere e os demais reutilizem. `Relatorio.reutilizado` registra se a emissão veio do arquivo.

## Alternativas consideradas

ReportLab; navegador headless; fila assíncrona (Celery + Redis) — adiada (D-01 do P3) porque a reutilização resolveu o cenário medido sem nova infraestrutura.

## Consequências

(+) Fonte única. (+) Ensaio P4 (Gunicorn 3 workers, PostgreSQL 16, 2 vCPUs): 50 exportações simultâneas com p95 0,38 s (documento pronto) e 1,43 s (documento ainda não gerado). (−) Se a regra de severidade mudar, os documentos gravados precisam ser invalidados — feito pelo comando `recalcular_severidade` (DT-04). (−) Depende de Pango no sistema e do volume de mídia (backup em `scripts/backup.sh`).
