#!/usr/bin/env bash
# Database setup for Vercel + Neon, run from your own machine.
#   setup-db.sh            first time: roles, migrations, Vercel variables
#   setup-db.sh migrate    later releases: migrations only
# Needs psql, uv and a linked Vercel project (`vercel link`). Secrets are never printed.
set -euo pipefail
cd "$(dirname "$0")/../.."
saved=.env.vercel.migrator  # ignored by git and by Vercel uploads
export PGSSLROOTCERT="${PGSSLROOTCERT:-/etc/ssl/cert.pem}"
[ -f "$PGSSLROOTCERT" ] || export PGSSLROOTCERT=/etc/ssl/certs/ca-certificates.crt
ssl="${DB_SSL:-verify-full}"

migrate() {
  (cd apps/api && MIGRATOR_DATABASE_URL="$1" uv run alembic upgrade head)
}

if [ "${1:-}" = migrate ]; then
  [ -f "$saved" ] || { echo "$saved is missing: run setup-db.sh without arguments" >&2; exit 1; }
  migrate "$(cat "$saved")"
  exit 0
fi

[ -f .vercel/project.json ] || { echo "Run 'vercel link' first." >&2; exit 1; }
# Take the owner URL from the Neon integration's variables; ask if Vercel masks it.
if [ -z "${OWNER_URL:-}" ]; then
  pulled="$(mktemp -d)"
  trap 'rm -rf "$pulled"' EXIT
  vercel env pull "$pulled/env" --environment=production --yes >/dev/null 2>&1 || true
  if [ -f "$pulled/env" ]; then
    OWNER_URL="$(sed -nE 's/^(OWNER_)?DATABASE_URL_UNPOOLED="?([^"]*)"?$/\2/p' "$pulled/env" | head -1)"
  fi
  rm -rf "$pulled"
  case "${OWNER_URL:-}" in postgres*) ;; *) OWNER_URL="" ;; esac  # masked as [SENSITIVE]
fi
if [ -z "${OWNER_URL:-}" ]; then
  read -rsp "Neon owner URL, direct (the DATABASE_URL_UNPOOLED value): " OWNER_URL
  echo
fi
rest="${OWNER_URL#*@}"
host="${rest%%/*}"
db="${rest#*/}"
db="${db%%\?*}"
[ -n "$host" ] && [ -n "$db" ] || { echo "That is not a database URL." >&2; exit 1; }
case "$host" in
  *-pooler.*) echo "Use the direct (unpooled) URL, not the pooled one." >&2; exit 1 ;;
  ep-*) pooled="${host%%.*}-pooler.${host#*.}" ;;
  *) pooled="$host" ;;
esac

migrator_pw="$(openssl rand -hex 24)"
runtime_pw="$(openssl rand -hex 24)"
# Passwords go in on stdin, so they never show up in the process list.
{
  printf '\\set migrator_pw %s\n\\set runtime_pw %s\n' "$migrator_pw" "$runtime_pw"
  cat infra/vercel/neon-roles.sql
} | psql "$OWNER_URL" -q >/dev/null

migrator_url="postgresql+asyncpg://app_migrator:${migrator_pw}@${host}/${db}?ssl=${ssl}"
(umask 077 && printf '%s\n' "$migrator_url" > "$saved")
migrate "$migrator_url"

put() { printf '%s' "$2" | vercel env add "$1" production --sensitive --force >/dev/null; echo "set $1"; }
put APP_DATABASE_URL "postgresql+asyncpg://app_runtime:${runtime_pw}@${pooled}/${db}?ssl=${ssl}"
put ENV production
put JWT_SECRET "$(openssl rand -hex 32)"
put CRON_SECRET "$(openssl rand -hex 32)"
echo "Database ready. Migration URL saved in $saved (keep it private)."
