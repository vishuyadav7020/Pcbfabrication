#!/usr/bin/env bash
# Update settings in .env safely: ./scripts/set-env.sh KEY=VALUE [KEY=VALUE ...]
# Only non-secret keys on the allow-list can be changed. A timestamped backup is kept.
# Secrets: put the value in an environment variable and pass KEY=@ENVVAR, e.g.
#   EMAIL_PW=... ./scripts/set-env.sh EMAIL_HOST_PASSWORD=@EMAIL_PW   (the value is never printed)
set -euo pipefail
cd "$(dirname "$0")/.."
ALLOWED="SITE_URL S3_PUBLIC_URL DJANGO_ALLOWED_HOSTS DJANGO_CSRF_TRUSTED_ORIGINS SECURE_COOKIES SECURE_HSTS_SECONDS HTTP_BIND HTTP_PORT ADMIN_EMAIL ADMIN_NOTIFY_EMAIL PAY_LATER_FOR_ALL LOG_LEVEL EMAIL_HOST EMAIL_PORT EMAIL_HOST_USER EMAIL_USE_TLS DEFAULT_FROM_EMAIL"
SECRET_ALLOWED="EMAIL_HOST_PASSWORD"   # only settable from an environment variable (KEY=@VAR)
[ -f .env ] || { echo "error: .env not found in $(pwd)"; exit 1; }
[ $# -gt 0 ] || { echo "usage: $0 KEY=VALUE ..."; exit 1; }
resolve() {  # prints the value for a pair, reading @VAR from the environment
  local key="${1%%=*}" value="${1#*=}"
  if [[ "$value" == @* ]]; then
    [[ " $SECRET_ALLOWED " == *" $key "* ]] || { echo "error: $key can't be set from a secret" >&2; return 1; }
    local var="${value#@}"
    [[ "$var" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || { echo "error: bad variable name for $key" >&2; return 1; }
    value="${!var:-}"
    value="${value//[[:space:]]/}"   # app passwords are shown with spaces
    [ -n "$value" ] || { echo "error: the secret for $key is empty" >&2; return 1; }
  fi
  printf '%s' "$value"
}
for pair in "$@"; do
  key="${pair%%=*}"
  [[ "$pair" == *=* ]] || { echo "error: '$pair' is not KEY=VALUE"; exit 1; }
  [[ " $ALLOWED $SECRET_ALLOWED " == *" $key "* ]] || { echo "error: $key can't be changed this way (allowed: $ALLOWED)"; exit 1; }
  value="$(resolve "$pair")" || exit 1
  if [[ " $SECRET_ALLOWED " == *" $key "* && "${pair#*=}" != @* ]]; then
    echo "error: set $key from an environment variable (KEY=@VAR) so it never appears in logs"; exit 1
  fi
  [[ "$value" != *$'\n'* && "$value" != *'"'* && "$value" != *"'"* ]] || { echo "error: $key has quotes or line breaks"; exit 1; }
  [[ "$key" == "DEFAULT_FROM_EMAIL" || "$value" != *' '* ]] || { echo "error: $key has spaces"; exit 1; }
done
backup=".env.bak-$(date +%Y%m%d-%H%M%S)"
cp -p .env "$backup"
for pair in "$@"; do
  key="${pair%%=*}"; value="$(resolve "$pair")"
  if grep -qE "^${key}=" .env; then
    KEY="$key" VALUE="$value" awk -F= -v OFS== '$1 == ENVIRON["KEY"] { print ENVIRON["KEY"], ENVIRON["VALUE"]; next } { print }' .env > .env.tmp
    cat .env.tmp > .env && rm -f .env.tmp   # keep the file's permissions
  else
    printf '%s=%s\n' "$key" "$value" >> .env
  fi
  if [[ " $SECRET_ALLOWED " == *" $key "* ]]; then echo "set $key=******** (from secret)"; else echo "set $key=$value"; fi
done
ls -1t .env.bak-* 2>/dev/null | tail -n +6 | xargs -r rm -f   # keep the 5 newest backups
echo "backup of the previous file: $backup"
