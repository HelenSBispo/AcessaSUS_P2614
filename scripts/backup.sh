#!/usr/bin/env sh
# Backup manual (DT-07): banco PostgreSQL + volume de evidências/relatórios.
# O serviço "backup" do docker-compose.yml já faz isso automaticamente todo dia.
# Uso: ./scripts/backup.sh [pasta_destino]       (padrão: ./backups)
# Restauração: ./scripts/restaurar.sh backups/AAAAMMDD-HHMMSS
set -eu
DESTINO="${1:-backups}/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$DESTINO"
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d acessasus --clean --if-exists' | gzip -9 > "$DESTINO/banco.sql.gz"
docker compose exec -T web tar -czf - -C /app media > "$DESTINO/media.tar.gz"
echo "Backup gravado em $DESTINO"
ls -lh "$DESTINO"
