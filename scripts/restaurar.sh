#!/usr/bin/env sh
# Restaura um backup criado por scripts/backup.sh (DT-07).
# Uso: ./scripts/restaurar.sh backups/AAAAMMDD-HHMMSS
set -eu
ORIGEM="${1:?informe a pasta do backup}"
docker compose exec -T db sh -c 'psql -q -U "$POSTGRES_USER" -d acessasus' < "$ORIGEM/banco.sql"
docker compose exec -T web sh -c 'rm -rf /app/media/* && tar -xzf - -C /app' < "$ORIGEM/media.tar.gz"
echo "Backup $ORIGEM restaurado."
