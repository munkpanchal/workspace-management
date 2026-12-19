#!/bin/sh
# Restore a dump from S3 into an EMPTY database.
#   restore.sh <key|latest> <target-database>
# The roles (app_migrator, app_runtime) and the target database must already exist, which the
# Postgres init script on a fresh server guarantees. The target must hold no tables unless
# FORCE=1 is set, so a restore cannot silently merge into live data.
set -eu
: "${BACKUP_BUCKET:?set BACKUP_BUCKET}"
src="${1:?usage: restore.sh <key|latest> <target-database>}"
target="${2:?usage: restore.sh <key|latest> <target-database>}"
prefix="${BACKUP_PREFIX:-db}"

if [ "$src" = "latest" ]; then
  src="$(aws s3api list-objects-v2 --bucket "$BACKUP_BUCKET" --prefix "${prefix}/" \
    --query 'sort_by(Contents,&LastModified)[-1].Key' --output text)"
  [ -n "$src" ] && [ "$src" != "None" ] || { echo "no backups under ${prefix}/" >&2; exit 1; }
fi
echo "restoring s3://${BACKUP_BUCKET}/${src} into ${target}"

file="/tmp/restore.dump"
trap 'rm -f "$file"' EXIT
aws s3 cp "s3://${BACKUP_BUCKET}/${src}" "$file" --only-show-errors
want="$(aws s3api head-object --bucket "$BACKUP_BUCKET" --key "$src" --query Metadata.sha256 --output text)"
have="$(sha256sum "$file" | cut -d' ' -f1)"
if [ "$want" != "None" ] && [ "$want" != "$have" ]; then
  echo "checksum mismatch: stored $want, downloaded $have" >&2
  exit 1
fi

tables="$(psql --no-password -d "$target" -Atc "select count(*) from pg_tables where schemaname='public'")"
if [ "$tables" != "0" ] && [ "${FORCE:-0}" != "1" ]; then
  echo "${target} already has ${tables} tables; refusing. Use an empty database, or FORCE=1." >&2
  exit 1
fi

if [ "${FORCE:-0}" = "1" ]; then
  pg_restore --no-password --dbname="$target" --exit-on-error --single-transaction \
    --clean --if-exists "$file"
else
  pg_restore --no-password --dbname="$target" --exit-on-error --single-transaction "$file"
fi

psql --no-password -d "$target" -Atc "select 'alembic_version=' || version_num from alembic_version"
psql --no-password -d "$target" -Atc "select 'tables=' || count(*) from pg_tables where schemaname='public'"
echo "restore ok"
