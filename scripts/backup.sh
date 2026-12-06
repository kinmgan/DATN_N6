#!/usr/bin/env bash
# SEC-04: backup Postgres (pg_dump -Fc) + volume MinIO (tar.gz) vào backups/<timestamp>/.
# Dùng:  scripts/backup.sh            (hoặc: make backup)
# Biến:  COMPOSE_FILES="-f deploy/docker-compose.yml"  (prod: thêm -f deploy/docker-compose.prod.yml thay thế)
#        BACKUP_DIR=backups  KEEP_DAYS=14  PROJECT=credit  ENV_FILE=backend/.env
set -euo pipefail
cd "$(dirname "$0")/.."

ENV_FILE="${ENV_FILE:-backend/.env}"
COMPOSE_FILES="${COMPOSE_FILES:--f deploy/docker-compose.yml}"
BACKUP_DIR="${BACKUP_DIR:-backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
PROJECT="${PROJECT:-credit}"
HELPER_IMAGE="${HELPER_IMAGE:-alpine}"   # image có tar+sh; offline thì đặt image sẵn có, vd postgres:16-alpine
dc() { docker compose --env-file "$ENV_FILE" $COMPOSE_FILES "$@"; }

# đọc biến POSTGRES_* từ env file (nếu có), mặc định như compose
getv() { grep -E "^$1=" "$ENV_FILE" 2>/dev/null | tail -1 | cut -d= -f2- | tr -d '\r' || true; }
PGUSER="${POSTGRES_USER:-$(getv POSTGRES_USER)}"; PGUSER="${PGUSER:-credit}"
PGDB="${POSTGRES_DB:-$(getv POSTGRES_DB)}"; PGDB="${PGDB:-credit}"

TS="$(date +%Y%m%d-%H%M%S)"
OUT="$BACKUP_DIR/$TS"
mkdir -p "$OUT"
echo ">> Backup vào $OUT"

echo ">> [1/3] Postgres ($PGDB)"
dc exec -T postgres pg_dump -U "$PGUSER" -d "$PGDB" -Fc > "$OUT/postgres.dump"
[ -s "$OUT/postgres.dump" ] || { echo "LỖI: postgres.dump rỗng"; exit 1; }

echo ">> [2/3] MinIO (volume ${PROJECT}_minio_data)"
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint "" -v "${PROJECT}_minio_data:/data:ro" -v "$(pwd)/$OUT:/backup" "$HELPER_IMAGE" \
  tar czf /backup/minio.tgz -C /data .
[ -s "$OUT/minio.tgz" ] || { echo "LỖI: minio.tgz rỗng"; exit 1; }

echo ">> [3/3] Checksum + dọn bản cũ > $KEEP_DAYS ngày"
( cd "$OUT" && sha256sum postgres.dump minio.tgz > SHA256SUMS )
find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -mtime +"$KEEP_DAYS" -exec rm -rf {} + 2>/dev/null || true
echo ">> Xong: $OUT ($(du -sh "$OUT" | cut -f1))"
