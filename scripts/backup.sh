#!/usr/bin/env sh
# Backup do ambiente de demonstração (DT-07): banco PostgreSQL + volume de evidências/relatórios.
# Uso: ./scripts/backup.sh [pasta_destino]       (padrão: ./backups)
# Restauração: ./scripts/restaurar.sh backups/AAAAMMDD-HHMMSS
set -eu
DESTINO="${1:-backups}/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$DESTINO"
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d acessasus --clean --if-exists' > "$DESTINO/banco.sql"
docker compose exec -T web tar -czf - -C /app media > "$DESTINO/media.tar.gz"
echo "Backup gravado em $DESTINO"
ls -lh "$DESTINO"
