#!/usr/bin/env sh
# Backup automático (serviço "backup" do docker-compose.yml): banco + evidências/relatórios a cada
# BACKUP_INTERVALO_HORAS (padrão 24) e remoção dos backups com mais de BACKUP_RETENCAO_DIAS (padrão 14).
# Restauração: ./scripts/restaurar.sh backups/AAAAMMDD-HHMMSS
set -eu
INTERVALO="${BACKUP_INTERVALO_HORAS:-24}"
RETENCAO="${BACKUP_RETENCAO_DIAS:-14}"
export PGPASSWORD="${POSTGRES_PASSWORD:?defina POSTGRES_PASSWORD}"

fazer_backup() {
  destino="/backups/$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$destino.tmp"
  pg_dump -h db -U "${POSTGRES_USER:-acessasus}" -d acessasus --clean --if-exists | gzip -9 > "$destino.tmp/banco.sql.gz"
  tar -czf "$destino.tmp/media.tar.gz" -C / media
  mv "$destino.tmp" "$destino"   # só aparece completo: um backup pela metade nunca é usado
  echo "$(date -Iseconds) backup gravado em $destino ($(du -sh "$destino" | cut -f1))"
  find /backups -mindepth 1 -maxdepth 1 -type d -name '20*' -mtime +"$RETENCAO" -exec rm -rf {} +
  find /backups -mindepth 1 -maxdepth 1 -type d -name '*.tmp' -mmin +120 -exec rm -rf {} +
}

while true; do
  fazer_backup || echo "$(date -Iseconds) ERRO: backup falhou" >&2
  sleep $((INTERVALO * 3600))
done
