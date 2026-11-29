# ADR-03 — Evidências em arquivos com metadados no banco

- **Status:** Aceita — implementada; **revisada no P4** (exibição autenticada e consistência em falhas)
- **Data:** 2026-11-21 (revisão: 2026-11-28)
- **Drivers/ASR:** RF003, RN02, RN04, ASR-02, ASR-06

## Contexto

Capturas de tela precisam ser guardadas sem inflar o banco, validadas (tipo, assinatura binária, 5 MB) e vistas apenas por quem pode ver a auditoria.

## Decisão

Arquivos em `MEDIA_ROOT/evidencias/AAAA/MM/`, metadados em `Evidencia`. Validação de extensão, assinatura e tamanho no formulário.

**Revisão P4:** (1) as capturas são servidas pela view autenticada `auditorias:evidencia_arquivo`, que aplica a mesma regra de visibilidade da auditoria (`pode_ver_auditoria`), com `X-Content-Type-Options: nosniff` (DT-03); a pasta de mídia continua sem rota pública com `DEBUG=0`. (2) No relatório exportado a captura vai embutida (data URI), para o HTML ser autocontido. (3) Se a transação do registro falhar depois do upload, o serviço apaga os arquivos gravados; a exclusão de evidência só remove o arquivo após o commit (`transaction.on_commit`) (DT-06).

## Alternativas consideradas

BLOB no banco; armazenamento de objetos (S3/MinIO).

## Consequências

(+) Simples e barato; acesso controlado. (−) Backup precisa cobrir banco e volume (DT-07, `scripts/backup.sh`). (−) Arquivos servidos pelo processo Django (aceitável no volume do MVP).
