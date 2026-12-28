# Runbook

One EC2 host runs the whole stack with Docker Compose: Nginx (TLS, the SPA, `/api` proxy), API, worker, one beat, Postgres, Redis. Images are built by GitHub Actions, tagged with the Git SHA, and pushed to GHCR. Files and backups go to S3.

Facts verified by rehearsal on a laptop (self-signed certificate, throwaway MinIO as S3): deploy, health gate, automatic rollback of a crashing release, manual rollback, backup to S3, restore into a scratch database. Not rehearsed: EC2 itself, Let's Encrypt issuance, GHCR pushes, the GitHub Actions workflow, real AWS S3 and IAM. Do a first deploy to a staging host before trusting them.

## One-time host setup

1. Ubuntu LTS EC2 instance. Security group: 80 and 443 from anywhere, 22 from your IP only. No other inbound port. Postgres and Redis publish nothing.
2. Install Docker Engine with the Compose plugin and `curl`. Create user `deploy` in the `docker` group. Create `/opt/agency` owned by it.
3. DNS: an A record for `SITE_DOMAIN` to the instance.
4. Certificate (host certbot, webroot mode so Nginx keeps running):
   ```sh
   sudo mkdir -p /var/www/certbot
   sudo certbot certonly --standalone -d apnalekhajokha.in   # first time only, before Nginx is up
   ```
   Renewals use the webroot: `certbot renew --webroot -w /var/www/certbot --deploy-hook "docker exec agency-web-1 nginx -s reload"`, run twice daily from `/etc/cron.d/certbot` (the package installs a timer; add the deploy hook to `/etc/letsencrypt/renewal/<domain>.conf`). Check with `certbot renew --dry-run`.
5. Instance role (preferred over keys): read and write on the files bucket, and on the backup prefix. Leave `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `BACKUP_ACCESS_KEY` and `BACKUP_SECRET_KEY` empty so boto3 and the AWS CLI use the role. Set `S3_ENDPOINT_URL` empty for real AWS.
6. `/opt/agency/.env.prod`, mode 600, from `.env.prod.example`. Generate secrets with `openssl rand -hex 32`. The API refuses to start in production with a `CHANGE_ME` secret, insecure cookies, or a non-https origin.
7. Bucket for backups: versioning on, block public access, lifecycle rule that expires `db/` objects after 30 days (and noncurrent versions after 7).
8. GitHub: create environment `production` with a required reviewer. Secrets: `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY` (a key used only for this), `DEPLOY_KNOWN_HOSTS` (output of `ssh-keyscan -t ed25519 host`, checked against the fingerprint in the EC2 console). GHCR packages must be readable by the token used on the host: the workflow logs in with the job's `GITHUB_TOKEN` for the duration of the deploy and logs out after.
9. Backup cron on the host, as `deploy`, `/etc/cron.d/lekha-backup`:
   ```
   30 2 * * * deploy cd /opt/agency && TAG=$(cat .deploy/current) docker compose --env-file .env.prod -f compose.prod.yaml --profile tools run --rm backup backup.sh >> /var/log/lekha-backup.log 2>&1
   ```
   Alert on a missing line for the day (for example a dead-man check such as healthchecks.io called from the script's success path, not added yet).

## Deploy

Merging to `main` runs CI. When CI succeeds the `deploy` workflow builds `lekhajokha-api`, `lekhajokha-web` (prod target) and `lekhajokha-backup` tagged with the commit SHA, waits for approval on `production`, copies `compose.prod.yaml`, `deploy/deploy.sh` and `postgres/01-roles.sh` to `/opt/agency`, and runs `deploy/deploy.sh <sha>`.

`deploy.sh` does, in order: pull images, start Postgres and Redis, **back up the database to S3** (skipped on the first deploy), run `alembic upgrade head` as `app_migrator`, start api, worker, beat and web, then the **health gate**: `https://SITE_DOMAIN/api/v1/readyz` (database and Redis) and `/` answer 200 through Nginx and all six services are running. Up to 30 tries, 5 s apart (`GATE_TRIES`, `GATE_DELAY`). If the gate fails it prints the logs and **starts the previous tag again**, then exits non-zero so the workflow shows red. State is in `/opt/agency/.deploy/{current,previous}`.

By hand: `cd /opt/agency && ./deploy/deploy.sh <sha>`.

## Rollback

Automatic when the gate fails. Manual, to the release before the current one:

- Actions: run the `deploy` workflow with action `rollback`, or
- Host: `cd /opt/agency && ./deploy/deploy.sh --rollback`.

Rollback swaps containers only. **The database stays at the newer schema.** It is safe only if every migration is backward compatible with the release before it:

- Add columns nullable or with a default, add tables and indexes: safe.
- Never drop or rename a column or table in the same release that stops using it. Ship the code first, drop in a later release (expand, then contract).
- A migration that cannot be made compatible needs a restore (below), which loses writes made since the backup. Say so in the pull request.

Migration `0007` only adds a policy pair and a function, so it is safe to roll back across.

## Backup and restore

`backup.sh` runs `pg_dump --format=custom` as the Postgres superuser (the schema uses FORCE ROW LEVEL SECURITY, so any other role would dump nothing), checks the dump lists, uploads it with server-side encryption to `s3://BACKUP_BUCKET/db/agency-<UTC stamp>.dump` with its SHA-256 as metadata, then confirms the stored size.

Restore always goes into an empty database first, and you switch over only after checking it:

```sh
cd /opt/agency && export TAG=$(cat .deploy/current)
D="docker compose --env-file .env.prod -f compose.prod.yaml"
$D exec postgres psql -U postgres -d agency -c "create database agency_restore owner app_migrator"
$D --profile tools run --rm -e PGDATABASE=agency_restore backup restore.sh latest agency_restore
# or a specific object: restore.sh db/agency-20261219T201818Z.dump agency_restore
```

It checks the SHA-256, refuses a non-empty target (unless `FORCE=1`), restores in one transaction, and prints the Alembic revision and table count. Then compare with the live database (row counts of `organizations`, `invoices`, `payments`, `audit_log`; `select count(*) from pg_policies`) and confirm `app_runtime` still sees only its own org's rows.

To cut over: stop `api worker beat`, `ALTER DATABASE agency RENAME TO agency_old` and `agency_restore RENAME TO agency` (after terminating connections), start the services, run the gate. Keep `agency_old` until the restore is confirmed good, then drop it deliberately.

Rehearse a restore after any change to the schema tooling and at least quarterly. Last rehearsal: Phase 7, locally, restored 22 tables at revision 0007, identical counts, 19 forced-RLS tables, 28 policies, `audit_log` grants for `app_runtime` still INSERT and SELECT only.

Redis holds rate-limit counters and the Celery queue, nothing that needs backing up. Uploaded files live in S3 (enable bucket versioning there).

## Secrets

Only `/opt/agency/.env.prod` (mode 600) and GitHub environment secrets hold secrets. They are not in Git, Dockerfiles, images or the frontend bundle. Rotation:

- `JWT_SECRET`: change, redeploy; every user is signed out.
- DB passwords: `ALTER ROLE app_runtime PASSWORD '...'` in Postgres, update `.env.prod`, redeploy.
- Deploy SSH key: replace the GitHub secret and `authorized_keys` together.

## Operations

- Logs: `docker compose ... logs -f api`. JSON files rotate at 10 MB x 5 per service. Every request carries `X-Request-ID`; quote it in bug reports and grep the API log for it. Logs never contain secrets or passwords by design; if you find one, treat it as a leak and rotate.
- Rate limits: Nginx limits per IP (`zones.conf`, 30 req/s general, 5 req/s on `/api/v1/auth/`). The API limits auth endpoints (by IP and account) and exports, sends and PDFs (per user) in Redis. Nginx overwrites `X-Forwarded-For` with the TCP peer, so a client cannot spoof its address to dodge limits. If you put a load balancer or CDN in front, the peer is then the proxy: change `api-proxy.conf` to trust the proxy's header, or all users share one limit.
- Exactly one `beat`. Do not scale it. `worker` can scale.
- Idempotency keys older than 7 days are purged nightly at 03:00 UTC by `maintenance.purge_idempotency_keys`.
- Disk: `docker system df`; `docker image prune -a --filter until=168h` weekly keeps recent tags for rollback.

## Incidents

- Site down, host up: `docker compose ... ps`, then `logs --tail=100 web api`. Nginx exits if its certificate files are missing or unreadable.
- Certificate expired: `certbot renew`, then `docker exec agency-web-1 nginx -s reload`.
- Bad release that passed the gate: rollback, then fix forward.
- Data loss or corruption: stop writes (`stop api worker beat`), restore into `agency_restore`, verify, cut over.
- Suspected cross-tenant leak: treat as critical. Stop the API, keep logs, then investigate with `docs/rls.md`.

## Vercel

An alternative to the Docker host. `vercel.json` builds two services in one project: the SPA, and the API from `apps/api/Dockerfile.vercel` (Container Runtime, beta). There is no worker or beat: `TASK_BACKEND=inline` renders and emails inside the request (no automatic retries), and Vercel Cron calls `/api/v1/cron/*`. Commercial use needs the Pro plan.

### First deploy

1. `vercel link` in the repo root.
2. Add Neon: project > Storage > Neon, the region nearest `regions` in `vercel.json` (`iad1` is us-east-1; a distant database adds seconds per request). Leave Neon Auth and the Data API off. The integration sets `DATABASE_URL` to the owner role; the app reads `APP_DATABASE_URL` instead, and refuses to start in production on a role that bypasses row level security.
3. Add Upstash Redis from the same page. Rate limiting fails closed without it.
4. `./infra/vercel/setup-db.sh` and paste Neon's direct (unpooled) connection string when asked: Neon console > Connect, with Connection pooling off. It creates `app_migrator` and `app_runtime`, runs the migrations and sets `APP_DATABASE_URL`, `ENV`, `JWT_SECRET` and `CRON_SECRET`.
5. Add Blob storage: project > Storage > Blob, access **Private** (it cannot be changed later). When connecting it, tick **Add a read-write token env var**, so `BLOB_READ_WRITE_TOKEN` is set.
6. Add the variables below, then `vercel deploy --prod`.

| Name | Value |
| --- | --- |
| `REDIS_URL` | Upstash `rediss://` URL, if the integration did not set this name |
| `ALLOWED_ORIGINS` | every exact origin people use, comma separated (apex, `www` and the `vercel.app` alias). A missing one gets 403 `csrf_rejected` on session refresh |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM` | mail provider (`SMTP_STARTTLS` defaults to true) |

Do not add `MIGRATOR_DATABASE_URL` to Vercel. Keep preview deployments off the production database.

### Release

```sh
./infra/vercel/setup-db.sh migrate   # only when there is a new migration
vercel deploy --prod
```

Crons run on production deployments only. Running `setup-db.sh` without arguments again rotates both database passwords and both secrets, which signs everyone out.
