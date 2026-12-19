#!/bin/sh
# Dump the database and upload it to S3. Needs the superuser: the schema uses FORCE ROW LEVEL
# SECURITY, so any other role would dump empty tables (or refuse). Run from the host's cron or
# before a deploy; see docs/runbook.md.
#
# Env: PGHOST PGUSER PGPASSWORD PGDATABASE, BACKUP_BUCKET, optional BACKUP_PREFIX (default db),
#      BACKUP_SSE (default AES256, empty to turn off), AWS_ENDPOINT_URL for non-AWS S3,
#      AWS credentials (or an instance role).
set -eu
: "${BACKUP_BUCKET:?set BACKUP_BUCKET}"
prefix="${BACKUP_PREFIX:-db}"
sse="${BACKUP_SSE-AES256}"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
file="/tmp/${PGDATABASE}-${stamp}.dump"
key="${prefix}/${PGDATABASE}-${stamp}.dump"
trap 'rm -f "$file"' EXIT

pg_dump --format=custom --no-password --file="$file"
# A dump that cannot be listed cannot be restored, so fail now rather than during a disaster.
pg_restore --list "$file" >/dev/null
size="$(wc -c <"$file" | tr -d ' ')"
[ "$size" -gt 1024 ] || { echo "backup is suspiciously small ($size bytes)" >&2; exit 1; }

sum="$(sha256sum "$file" | cut -d' ' -f1)"
set -- s3 cp "$file" "s3://${BACKUP_BUCKET}/${key}" --metadata "sha256=${sum}" --only-show-errors
[ -z "$sse" ] || set -- "$@" --sse "$sse"
aws "$@"
# Confirm the object is there with the size we sent.
remote="$(aws s3api head-object --bucket "$BACKUP_BUCKET" --key "$key" --query ContentLength --output text)"
[ "$remote" = "$size" ] || { echo "uploaded size $remote differs from $size" >&2; exit 1; }
echo "backup ok: s3://${BACKUP_BUCKET}/${key} ${size} bytes sha256=${sum}"
