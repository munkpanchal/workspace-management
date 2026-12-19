#!/bin/sh
# Release a Git-SHA tag on this host, or roll back to the previous one.
#   ./deploy.sh <tag>        back up, migrate, start the release, gate on health, else roll back
#   ./deploy.sh --rollback   go back to the tag that was live before the current one
#
# Runs on the server. It lives in <dir>/deploy/ next to compose.prod.yaml, .env.prod and postgres/
# in <dir>. State lives in <dir>/.deploy (current, previous). Needs docker compose and curl.
#
# Rolling back swaps containers, not the database: migrations stay applied. That is safe only
# while every migration is backward compatible with the previous release (add before you use,
# remove only after no release reads it). See docs/runbook.md.
set -eu
cd "$(dirname "$0")/.."

ENV_FILE="${ENV_FILE:-.env.prod}"
STATE=".deploy"
mkdir -p "$STATE"

dc() { docker compose --env-file "$ENV_FILE" -f compose.prod.yaml "$@"; }
say() { printf '%s %s\n' "$(date -u +%H:%M:%S)" "$*"; }

if [ -z "${HEALTH_URL:-}" ]; then
  domain="$(grep '^SITE_DOMAIN=' "$ENV_FILE" | cut -d= -f2-)"
  HEALTH_URL="https://${domain}/api/v1/readyz"
fi
# Extra curl flags, for a rehearsal with a self-signed certificate (HEALTH_CURL_OPTS=-k).
HEALTH_CURL_OPTS="${HEALTH_CURL_OPTS:-}"
GATE_TRIES="${GATE_TRIES:-30}"
GATE_DELAY="${GATE_DELAY:-5}"

# The release is healthy when /readyz (database and Redis) answers 200 through Nginx, the SPA is
# served, and every long-running service is up. Retries cover slow starts.
# gate <tag>: compose needs TAG for every command, and a VAR=x prefix on a shell function is not
# portable (bash keeps it, dash does not), so it is always passed explicitly.
gate() {
  tag="$1"
  i=1
  while [ "$i" -le "$GATE_TRIES" ]; do
    # shellcheck disable=SC2086
    if curl -fsS $HEALTH_CURL_OPTS -o /dev/null "$HEALTH_URL" \
      && curl -fsS $HEALTH_CURL_OPTS -o /dev/null "${HEALTH_URL%/api/*}/"; then
      running="$(TAG="$tag" dc ps --status running --services | sort | tr '\n' ' ')"
      case "$running" in
        *api*beat*postgres*redis*web*worker*) say "gate passed (attempt $i)"; return 0 ;;
      esac
    fi
    i=$((i + 1))
    sleep "$GATE_DELAY"
  done
  say "gate failed after $GATE_TRIES attempts"
  return 1
}

start_release() {
  TAG="$1" dc up -d --remove-orphans api worker beat web
}

current="$(cat "$STATE/current" 2>/dev/null || true)"
previous="$(cat "$STATE/previous" 2>/dev/null || true)"

if [ "${1:-}" = "--rollback" ]; then
  [ -n "$previous" ] || { say "no previous release recorded"; exit 1; }
  say "rolling back $current -> $previous"
  [ -n "${SKIP_PULL:-}" ] || TAG="$previous" dc pull api worker beat web
  start_release "$previous"
  gate "$previous" || { say "ROLLBACK UNHEALTHY: containers are on $previous, intervene"; exit 1; }
  printf '%s' "$previous" >"$STATE/current"
  printf '%s' "$current" >"$STATE/previous"
  say "rolled back to $previous"
  exit 0
fi

new="${1:?usage: deploy.sh <tag> | --rollback}"
say "deploying $new (current: ${current:-none})"

# SKIP_PULL=1 uses images already on the host (rehearsals with locally built tags).
if [ -z "${SKIP_PULL:-}" ]; then
  TAG="$new" dc pull migrate api worker beat web
  TAG="$new" dc --profile tools pull backup
fi
TAG="$new" dc up -d postgres redis

# Nothing below changes the running release until the backup and the migration have succeeded.
if [ -n "$current" ] && [ -z "${SKIP_BACKUP:-}" ]; then
  say "backing up before the migration"
  TAG="$new" dc --profile tools run --rm backup backup.sh
fi
say "migrating"
TAG="$new" dc run --rm migrate

say "starting $new"
start_release "$new"
if gate "$new"; then
  printf '%s' "$new" >"$STATE/current"
  [ -z "$current" ] || printf '%s' "$current" >"$STATE/previous"
  say "deployed $new"
  exit 0
fi

say "release $new is unhealthy; last log lines:"
TAG="$new" dc logs --tail=40 api web || true
if [ -n "$current" ]; then
  say "rolling back to $current"
  start_release "$current"
  if gate "$current"; then say "rolled back to $current"; else say "ROLLBACK ALSO UNHEALTHY: intervene"; fi
else
  say "no earlier release to roll back to"
fi
exit 1
