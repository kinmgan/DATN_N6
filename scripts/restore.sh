#!/usr/bin/env bash
# SEC-04: khôi phục từ thư mục backup do backup.sh tạo.
# Dùng:  scripts/restore.sh backups/20260101-120000 [--yes] [--db-only|--minio-only]
# Kiểm thử không phá dữ liệu thật:  RESTORE_DB=credit_restore_test scripts/restore.sh <dir> --yes --db-only
#   (tạo DB phụ rồi restore vào đó; DB chính KHÔNG bị đụng tới)
set -euo pipefail
cd "$(dirname "$0")/.."

SRC="${1:-}"; shift || true
[ -n "$SRC" ] && [ -d "$SRC" ] || { echo "Dùng: $0 <thư_mục_backup> [--yes] [--db-only|--minio-only]"; exit 1; }
YES=0; DO_DB=1; DO_MINIO=1
for a in "$@"; do case "$a" in
  --yes) YES=1;; --db-only) DO_MINIO=0;; --minio-only) DO_DB=0;; *) echo "Cờ lạ: $a"; exit 1;; esac; done

ENV_FILE="${ENV_FILE:-backend/.env}"
COMPOSE_FILES="${COMPOSE_FILES:--f deploy/docker-compose.yml}"
PROJECT="${PROJECT:-credit}"
HELPER_IMAGE="${HELPER_IMAGE:-alpine}"   # image có tar+sh; offline thì đặt image sẵn có, vd postgres:16-alpine
dc() { docker compose --env-file "$ENV_FILE" $COMPOSE_FILES "$@"; }
getv() { grep -E "^$1=" "$ENV_FILE" 2>/dev/null | tail -1 | cut -d= -f2- | tr -d '\r' || true; }
PGUSER="${POSTGRES_USER:-$(getv POSTGRES_USER)}"; PGUSER="${PGUSER:-credit}"
PGDB="${POSTGRES_DB:-$(getv POSTGRES_DB)}"; PGDB="${PGDB:-credit}"
TARGET_DB="${RESTORE_DB:-$PGDB}"

( cd "$SRC" && sha256sum -c SHA256SUMS ) || { echo "LỖI: checksum không khớp"; exit 1; }

if [ "$YES" -ne 1 ]; then
  echo "SẼ GHI ĐÈ: DB '$TARGET_DB' (nếu chọn DB) và/hoặc volume MinIO từ '$SRC'."
  read -r -p "Gõ 'restore' để tiếp tục: " ans
  [ "$ans" = "restore" ] || { echo "Hủy."; exit 1; }
fi

if [ "$DO_DB" -eq 1 ]; then
  echo ">> Restore Postgres vào DB '$TARGET_DB'"
  if [ "$TARGET_DB" != "$PGDB" ]; then
    dc exec -T postgres psql -U "$PGUSER" -d postgres -c "DROP DATABASE IF EXISTS \"$TARGET_DB\"" \
      -c "CREATE DATABASE \"$TARGET_DB\""
    dc exec -T postgres psql -U "$PGUSER" -d "$TARGET_DB" -c "CREATE EXTENSION IF NOT EXISTS vector"
  fi
  dc exec -T postgres pg_restore -U "$PGUSER" -d "$TARGET_DB" --clean --if-exists --no-owner --no-privileges < "$SRC/postgres.dump"
  echo ">> PROD: cấp lại quyền role ứng dụng (SEC-07): docker compose --env-file $ENV_FILE -f deploy/docker-compose.prod.yml run --rm migrate"
fi

if [ "$DO_MINIO" -eq 1 ]; then
  echo ">> Restore MinIO (dừng minio, giải nén vào volume ${PROJECT}_minio_data, bật lại)"
  dc stop minio
  MSYS_NO_PATHCONV=1 docker run --rm --entrypoint "" -v "${PROJECT}_minio_data:/data" -v "$(pwd)/$SRC:/backup:ro" "$HELPER_IMAGE" \
    sh -c "rm -rf /data/* /data/.[!.]* 2>/dev/null; tar xzf /backup/minio.tgz -C /data"
  dc start minio
fi
echo ">> Restore xong."
