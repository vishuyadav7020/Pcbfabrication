#!/usr/bin/env bash
# Update settings in .env safely: ./scripts/set-env.sh KEY=VALUE [KEY=VALUE ...]
# Only non-secret keys on the allow-list can be changed. A timestamped backup is kept.
set -euo pipefail
cd "$(dirname "$0")/.."
ALLOWED="SITE_URL S3_PUBLIC_URL DJANGO_ALLOWED_HOSTS DJANGO_CSRF_TRUSTED_ORIGINS SECURE_COOKIES SECURE_HSTS_SECONDS HTTP_BIND HTTP_PORT ADMIN_EMAIL ADMIN_NOTIFY_EMAIL PAY_LATER_FOR_ALL LOG_LEVEL"
[ -f .env ] || { echo "error: .env not found in $(pwd)"; exit 1; }
[ $# -gt 0 ] || { echo "usage: $0 KEY=VALUE ..."; exit 1; }
for pair in "$@"; do
  key="${pair%%=*}"; value="${pair#*=}"
  [[ "$pair" == *=* ]] || { echo "error: '$pair' is not KEY=VALUE"; exit 1; }
  [[ " $ALLOWED " == *" $key "* ]] || { echo "error: $key can't be changed this way (allowed: $ALLOWED)"; exit 1; }
  [[ "$value" != *$'\n'* && "$value" != *'"'* && "$value" != *"'"* && "$value" != *' '* ]] || { echo "error: $key has spaces, quotes or line breaks"; exit 1; }
done
backup=".env.bak-$(date +%Y%m%d-%H%M%S)"
cp -p .env "$backup"
for pair in "$@"; do
  key="${pair%%=*}"; value="${pair#*=}"
  if grep -qE "^${key}=" .env; then
    KEY="$key" VALUE="$value" awk -F= -v OFS== '$1 == ENVIRON["KEY"] { print ENVIRON["KEY"], ENVIRON["VALUE"]; next } { print }' .env > .env.tmp
    cat .env.tmp > .env && rm -f .env.tmp   # keep the file's permissions
  else
    printf '%s=%s\n' "$key" "$value" >> .env
  fi
  echo "set $key=$value"
done
ls -1t .env.bak-* 2>/dev/null | tail -n +6 | xargs -r rm -f   # keep the 5 newest backups
echo "backup of the previous file: $backup"
