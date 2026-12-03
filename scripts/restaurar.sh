#!/usr/bin/env sh
# Restaura um backup criado por scripts/backup.sh ou pelo serviço "backup" (DT-07).
# Uso: ./scripts/restaurar.sh backups/AAAAMMDD-HHMMSS
set -eu
ORIGEM="${1:?informe a pasta do backup}"
if [ -f "$ORIGEM/banco.sql.gz" ]; then
  gunzip -c "$ORIGEM/banco.sql.gz" | docker compose exec -T db sh -c 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d acessasus'
else
  docker compose exec -T db sh -c 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d acessasus' < "$ORIGEM/banco.sql"
fi
docker compose exec -T web sh -c 'rm -rf /app/media/* && tar -xzf - -C /app' < "$ORIGEM/media.tar.gz"
echo "Backup $ORIGEM restaurado."
