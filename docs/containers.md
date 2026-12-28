# Docker and Podman

Run from the repo root. Copy `.env.example` to `.env` and replace every `CHANGE_ME` first.

```sh
docker compose --env-file .env -f infra/compose.yaml up --build
podman compose --env-file .env -f infra/compose.yaml up --build
```

Web: http://localhost:5173 (the only frontend port; Nginx serves the SPA and proxies `/api`). Mailpit UI: http://localhost:8025. `pnpm dev` (Vite) uses the same port and refuses to start if the stack is up, so run one at a time.

## Where they differ

| Area | Docker | Podman | What the repo does |
| --- | --- | --- | --- |
| `depends_on` conditions | Fully honoured, including `service_completed_successfully` | Depends on the compose provider. `podman-compose` may start dependents early | API, worker and `migrate` retry their database connection with backoff, so start order is not trusted |
| Compose provider | Compose v2 plugin | `podman compose` delegates to `docker-compose` or `podman-compose`, whichever is installed | The dev stack uses only common features. `compose.prod.yaml` uses one profile (`tools`, for the backup job); `podman-compose` needs a version with profile support |
| Bind-mount labels | `:Z` is ignored where SELinux is off | `:Z` relabels the file on SELinux hosts (Fedora, RHEL) | The Postgres init script mount carries `:ro,Z` |
| Privileged ports | Daemon is root, any port works | Rootless cannot bind below 1024 | Dev publishes only ports above 1024. Production publishes 80 and 443 (`HTTP_PORT`, `HTTPS_PORT`): run Docker as root there, or on Podman set `net.ipv4.ip_unprivileged_port_start=80` or use ports above 1024 behind a firewall redirect |
| Image names | Short names resolve to Docker Hub | Short names prompt or fail without `unqualified-search-registries` | Every image is fully qualified (`docker.io/library/...`) |
| Host access | `host.docker.internal` on Docker Desktop only | `host.containers.internal` | Not used. Services reach each other by service name |
| Docker socket | `/var/run/docker.sock` | Different socket path | Never mounted |
| Volume ownership | Root-owned volumes | Rootless maps UID ranges, so bind-mounted data may be owned by a subuid | Only named volumes hold data. Containers run as non-root (API UID 10001, Nginx unprivileged) |
| `HEALTHCHECK` | Read from the image | Ignored for OCI-format images unless built with `--format docker` | Compose declares healthchecks for services that need one, and Postgres and Redis use their own |
| `--env-file` | Supported | Supported by `podman-compose`. Check your provider version | Documented command passes it explicitly |
| DNS inside Nginx | Embedded resolver at `127.0.0.11` | Network DNS (aardvark-dns), address differs | The production Nginx image reads the resolver from `/etc/resolv.conf` (`NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1`) and looks up the API per request, so a restarted API is found without reloading Nginx |
| `VAR=x` before a shell function | Not applicable | Not applicable | `deploy.sh` never relies on it: bash keeps the variable after the call and dash does not |

## Known gaps

- Object storage (MinIO) is not in the dev stack. Dev uses `STORAGE_BACKEND=local`. The S3 adapter was exercised only through the backup and restore rehearsal (the AWS CLI against a throwaway MinIO), not through the API's boto3 client.
- `podman compose` was never run (Podman is not installed on the author's machine), for the dev or the production stack. Run both on a Podman host and record any difference here.
- Production is documented in `docs/runbook.md`.
