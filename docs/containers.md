# Docker and Podman

Run from the repo root. Copy `.env.example` to `.env` and replace every `CHANGE_ME` first.

```sh
docker compose --env-file .env -f infra/compose.yaml up --build
podman compose --env-file .env -f infra/compose.yaml up --build
```

Web: http://localhost:8080 (Nginx serves the SPA and proxies `/api`). Mailpit UI: http://localhost:8025.

## Where they differ

| Area | Docker | Podman | What the repo does |
| --- | --- | --- | --- |
| `depends_on` conditions | Fully honoured, including `service_completed_successfully` | Depends on the compose provider. `podman-compose` may start dependents early | API, worker and `migrate` retry their database connection with backoff, so start order is not trusted |
| Compose provider | Compose v2 plugin | `podman compose` delegates to `docker-compose` or `podman-compose`, whichever is installed | Only the common Compose features are used (no profiles, no `extends`) |
| Bind-mount labels | `:Z` is ignored where SELinux is off | `:Z` relabels the file on SELinux hosts (Fedora, RHEL) | The Postgres init script mount carries `:ro,Z` |
| Privileged ports | Daemon is root, any port works | Rootless cannot bind below 1024 | All published ports are above 1024 |
| Image names | Short names resolve to Docker Hub | Short names prompt or fail without `unqualified-search-registries` | Every image is fully qualified (`docker.io/library/...`) |
| Host access | `host.docker.internal` on Docker Desktop only | `host.containers.internal` | Not used. Services reach each other by service name |
| Docker socket | `/var/run/docker.sock` | Different socket path | Never mounted |
| Volume ownership | Root-owned volumes | Rootless maps UID ranges, so bind-mounted data may be owned by a subuid | Only named volumes hold data. Containers run as non-root (API UID 10001, Nginx unprivileged) |
| `HEALTHCHECK` | Read from the image | Ignored for OCI-format images unless built with `--format docker` | Compose declares healthchecks for services that need one, and Postgres and Redis use their own |
| `--env-file` | Supported | Supported by `podman-compose`. Check your provider version | Documented command passes it explicitly |

## Known gaps

- Object storage (MinIO) is not in the Phase 0 stack. See the Phase 0 notes.
- `podman compose` was not run in Phase 0 (Podman is not installed on the author's machine). Run the command above on a Podman host and record any difference here.
