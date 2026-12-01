#!/usr/bin/env bash
# Back up the database and uploaded files. Run from the folder with docker-compose.yml:
#   ./scripts/backup.sh                # writes to ./backups/
#   KEEP_DAYS=30 ./scripts/backup.sh   # delete backups older than 30 days (default 14)
set -euo pipefail
cd "$(dirname "$0")/.."
stamp="$(date +%Y%m%d-%H%M%S)"
mkdir -p backups

echo "Backing up MongoDB…"
docker compose exec -T mongo mongodump --archive --gzip --db "${MONGODB_DB:-laminixpcb}" > "backups/mongo-${stamp}.archive.gz"

echo "Backing up uploaded files (SeaweedFS data)…"
docker compose exec -T s3 tar czf - -C /data . > "backups/files-${stamp}.tar.gz"

find backups -type f -mtime "+${KEEP_DAYS:-14}" -delete
ls -lh backups | tail -n 6
echo "Done. Copy the backups folder somewhere off this laptop (Google Drive, USB disk) regularly."
