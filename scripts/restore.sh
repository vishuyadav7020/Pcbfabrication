#!/usr/bin/env bash
# Restore a backup made by backup.sh. THIS REPLACES CURRENT DATA.
#   ./scripts/restore.sh backups/mongo-YYYYmmdd-HHMMSS.archive.gz backups/files-YYYYmmdd-HHMMSS.tar.gz
set -euo pipefail
cd "$(dirname "$0")/.."
mongo_archive="$1"; files_archive="${2:-}"
read -r -p "This will overwrite the live database${files_archive:+ and uploaded files}. Type RESTORE to continue: " answer
[ "$answer" = "RESTORE" ] || { echo "Cancelled."; exit 1; }

docker compose exec -T mongo mongorestore --archive --gzip --drop < "$mongo_archive"
if [ -n "$files_archive" ]; then
  docker compose stop s3
  docker compose run --rm --no-deps -T --entrypoint sh s3 -c 'rm -rf /data/* && tar xzf - -C /data' < "$files_archive"
  docker compose start s3
fi
docker compose restart backend
echo "Restore complete."
