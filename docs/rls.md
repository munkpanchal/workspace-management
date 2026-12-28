# Row-Level Security

Isolation is enforced in PostgreSQL as a backstop to the application checks. The API and workers
connect as `app_runtime` (not a superuser, no BYPASSRLS, owns no tables). Alembic runs as
`app_migrator`, which owns the schema. Every table with RLS uses `FORCE ROW LEVEL SECURITY`.

## Context

`tenant_context` (see `app/api/deps.py`) runs, inside the request transaction:

```sql
SELECT set_config('app.current_user', :user_id, true);  -- after the token is verified
SELECT set_config('app.current_org',  :org_id,  true);  -- after an active membership is confirmed
```

The `true` makes both settings transaction-local, so a pooled connection never carries a tenant
into the next request. Policies read them through `app_current_org()` and `app_current_user()`.

**Deviation from the spec's policy text.** After a transaction-local `set_config`, the setting
reads as an empty string, not NULL, on that connection. `''::uuid` raises an error instead of
returning zero rows. The functions use `NULLIF(current_setting(..., true), '')::uuid`, so a missing
setting is NULL and matches nothing. `test_reused_connection_without_setting_yields_zero_rows_not_an_error`
covers this.

Services commit as their last database step, because commit ends the transaction and with it the
settings.

## Policies

| Table | Kind | SELECT | INSERT / UPDATE / DELETE |
| --- | --- | --- | --- |
| `invitations` | tenant (`org_id`) | `org_id = current org` | same, with `WITH CHECK` |
| `memberships` | tenant, plus self-read | `org_id = current org` **or** `user_id = current user` | `org_id = current org` only |
| `organizations` | tenant key is `id` | `id = current org` **or** the user has a membership in it | `id = current org` only |
| `org_settings`, `clients`, `contacts`, `projects`, `project_costs` | tenant (`org_id`) | `org_id = current org` | same, with `WITH CHECK` |
| `audit_log` | tenant (`org_id`), append-only | `org_id = current org` | INSERT only; `UPDATE`, `DELETE` and `TRUNCATE` are revoked from `app_runtime` |
| `users` | global, no RLS | n/a | n/a |
| `refresh_tokens` | global, no RLS | n/a | n/a |

Why `memberships` reads are wider than writes: the organization picker, `/me` and the membership
lookup in `tenant_context` all need "my memberships across organizations" before any organization
is selected. Reads are limited to the caller's own rows. Writes always require a matching current
organization, so a user can never change a membership of an organization they have not entered.

Why `organizations` needs a membership clause: `/me` joins memberships to organizations before an
organization is chosen. The subselect on `memberships` is itself filtered by the memberships policy.

## Composite foreign keys

Child tables reference their parent as `(org_id, parent_id)`, so a row in organization A can never
point at a client or project of organization B, even if application code passes a foreign id. The
database rejects it with a foreign key violation (`test_children_cannot_point_at_another_tenants_parent`).
The API additionally returns 422 for a foreign id in a request body, so the violation is a backstop.

## Sign-up and invitations without a bypass

- **Sign-up.** The database generates the new organization id (`SELECT gen_random_uuid()`), the
  service sets it as the current organization and the new user as the current user, then inserts
  the organization and the owner membership. The INSERT policy (`id = current org`) passes.
- **Accept invitation.** The token is `<org_id>.<secret>`. The org id is not secret and selects the
  tenant for RLS. Only the SHA-256 of the whole token is stored. Consumption is one atomic
  `UPDATE ... WHERE accepted_at IS NULL AND expires_at > now() RETURNING`, so concurrent accepts
  admit exactly one caller.
- **Login and refresh** touch only `users` and `refresh_tokens`, which are global.

## Accepted risks on the global tables

- `app_runtime` can read all of `users`. The members endpoint always starts from `memberships`
  (RLS filtered) and joins `users`, so it only returns members of the current organization. Any
  new query that starts from `users` needs review.
- `refresh_tokens` rows are only reachable by hash, and hashes are not enumerable through the API.

## Rules for new tables

1. Add `org_id uuid NOT NULL`, `UNIQUE (org_id, id)`, `ENABLE` and `FORCE ROW LEVEL SECURITY`, and
   the policy `USING / WITH CHECK (org_id = (SELECT app_current_org()))`.
2. Children reference parents with composite foreign keys `(org_id, parent_id)`.
3. `test_every_tenant_table_has_forced_rls_and_a_policy` fails if a table with an `org_id` column
   lacks RLS or a policy. `tests/routes.py` must list every new tenant route.

## Platform superadmin

At most one account (`platform_admin`, one row) can list every organization and suspend or reactivate it. It reads no tenant business data: cross-tenant policies exist only on `organizations`, `memberships` and `org_suspensions`, only for `app_migrator`, and `app_runtime` reaches them only through `platform_list_orgs` and `platform_set_org_suspended`. Each change is written to the organization's audit log. Like `app.current_org`, `app.current_user` is set by the application, so these checks do not protect against code that can run arbitrary SQL as `app_runtime`.

Grant or move the role with migrator credentials. This also resets the account's password and ends its sessions:

```sh
docker compose --env-file .env -f infra/compose.yaml run --rm migrate python -m app.set_superadmin EMAIL
```

`podman compose` takes the same arguments. On Neon, run from `apps/api` with `MIGRATOR_DATABASE_URL` set to the saved migrator URL: `uv run python -m app.set_superadmin EMAIL`.
