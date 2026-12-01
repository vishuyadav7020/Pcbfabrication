#!/bin/sh
# Runs before gunicorn on every start: wait for MongoDB, apply migrations, make sure
# the upload bucket exists, and seed placeholder content on an empty database.
set -e

echo "Waiting for MongoDB…"
python - <<'PY'
import os, sys, time
from pymongo import MongoClient
uri = os.environ.get("MONGODB_URI", "mongodb://mongo:27017/?replicaSet=rs0")
for attempt in range(60):
    try:
        c = MongoClient(uri, serverSelectionTimeoutMS=2000)
        if c.admin.command("hello").get("isWritablePrimary"):
            print("MongoDB primary is ready")
            sys.exit(0)
    except Exception as exc:
        pass
    time.sleep(2)
print("MongoDB did not become ready in time", file=sys.stderr)
sys.exit(1)
PY

python manage.py migrate --noinput
python manage.py ensure_bucket
if [ "${SEED_ON_START:-1}" = "1" ]; then
  python manage.py seed_demo   # only fills empty collections; never overwrites your edits
fi
if [ -n "${ADMIN_EMAIL:-}" ]; then
  python manage.py make_admin "$ADMIN_EMAIL"
fi

exec "$@"
