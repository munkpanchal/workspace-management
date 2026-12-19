# Same major version as the server, so pg_dump never refuses with a version mismatch.
FROM docker.io/library/postgres:16.10-alpine
RUN apk add --no-cache aws-cli
COPY infra/backup/backup.sh infra/backup/restore.sh /usr/local/bin/
USER postgres
ENTRYPOINT []
