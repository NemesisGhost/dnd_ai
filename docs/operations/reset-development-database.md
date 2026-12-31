# Reset the development database

This guide discards the local **development** database and recreates it empty at the current migration head. It relies on the owner's 2026-12-03 decision that all pre-release application data is disposable ([ADR 0021 amendment A-1](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#49-amendment-a-1-disposable-pre-release-data-owner-decision-2026-12-03)). It converts nothing.

**Not yet authorized.** Run it only after the owner explicitly approves the reset of a named database. Recommended timing:
- after the C13 code is in the checkout the local API runs, so new player characters receive origins;
- before C14's build-scope revision (`155_build_scope`, P15-C14-S01-T02) is applied to that database, because that revision refuses a database that still holds builds ([C13 S02 plan §8.1](../delivery/p15-c13-s02-fresh-authoring-plan.md#81-dependent-c14-requirements-under-a-1)).

## 1. Scope

**In scope.** One database: the one the owner's local API (port 8000) and portal (5173) use, named by the owner.

**Never touched:**
- any deployment or production database;
- the per-session and throwaway test databases and clusters that `pytest` and `scripts/run_sharded_tests.py` create;
- other worktrees' databases;
- retired evidence dumps;
- the repository and `.env`;
- every other database on the same cluster.

## 2. Identify the target (owner)

The owner confirms the topology and the database name. Read the host, port and database name from `DATABASE_URL` in `.env` without printing the password.

- **(A) Compose:** the `db` service of a local Compose project ([Start locally](start-locally.md)), whose data lives in the project's `<project>_dnd_ai_pgdata` volume.
- **(B) Native PostgreSQL 18 cluster:** a database such as `dnd_ai` on `127.0.0.1:5432`. The cluster also hosts test databases, so drop only the named database, never the cluster.

Then stop everything connected to it: the local API, any worker, the portal dev server's API traffic, Foundry clients and open `psql` sessions. **The owner stops their own servers.**

## 3. Inventory before deleting (read-only)

Connect as a superuser to the target database, with `default_transaction_read_only=on`, and record:

```sql
SELECT version_num FROM core.alembic_version;
SELECT pg_get_userbyid(datdba) AS owner, pg_encoding_to_char(encoding) AS encoding, datcollate, datctype
  FROM pg_database WHERE datname = current_database();
SELECT nspname FROM pg_namespace
  WHERE nspname NOT LIKE 'pg\_%' AND nspname <> 'information_schema' ORDER BY 1;
SELECT count(*) FROM pg_stat_activity
  WHERE datname = current_database() AND backend_type = 'client backend' AND pid <> pg_backend_pid();
SELECT (SELECT count(*) FROM security.users) AS users, (SELECT count(*) FROM core.worlds) AS worlds,
       (SELECT count(*) FROM campaign.campaigns) AS campaigns, (SELECT count(*) FROM character.characters) AS characters,
       (SELECT count(*) FROM character.character_builds) AS builds, (SELECT count(*) FROM audit.change_log) AS audit_rows;
```

The connection count must be 0 before continuing.

A final dump ([Database recovery: backup](DATABASE_RECOVERY.md#backup)) is optional, at the owner's choice. A-1 does not require one.

## 4. What is deleted

**The whole database:** every application schema the inventory lists, and every row in them. That includes:
- **Accounts and sessions:** accounts, credentials, local sessions and activation tokens.
- **Access:** role assignments and memberships, grants, revelations and control assignments.
- **World content:** worlds, timelines, campaigns, characters, builds, portrayal and profiles.
- **History:** sessions, encounters, events, knowledge, imports and the audit history.
- **Integrations:** Foundry connections, devices and credentials, and other integration rows.
- **Schema bookkeeping:** `core.alembic_version`.

**Not deleted:**
- **Under (B):** cluster roles and their passwords (cluster-wide).
- **Under either topology:** the other databases, `.env`, and the repository.

Under (A) with `down -v`, the cluster and its roles go too.

**Side effects:**
- every browser session ends;
- Foundry clients must pair again;
- the administrator account must be bootstrapped again.

## 5. Recreate

### (B) Native cluster: drop and recreate one database (recommended for the native topology)

As a superuser on the maintenance database (`postgres`). This fails, safely, if anything is still connected; do not add `WITH (FORCE)`.

```sql
DROP DATABASE "<dev db>";
CREATE DATABASE "<dev db>" OWNER "<owner from §3>" ENCODING '<encoding>' LC_COLLATE '<datcollate>' LC_CTYPE '<datctype>' TEMPLATE template0;
GRANT CREATE ON DATABASE "<dev db>" TO migration_owner;
```

The last line restores the database-level privilege `001_bootstrap` granted, which a drop discards (see [Database recovery: concepts](DATABASE_RECOVERY.md#concepts-and-state-boundaries)). Then migrate to head with the same migration login and command used to create the database originally (Alembic reads `DATABASE_URL`):

```sh
uv run alembic -c database/alembic.ini upgrade head
```

### (A) Compose project

Either:
- drop and recreate the database inside the running `db` service exactly as in (B), through `docker compose exec db psql -U postgres`; or
- discard the whole project volume.

To discard the whole volume:

```sh
docker compose down -v          # deletes this project's containers and its dnd_ai_pgdata volume
docker compose up -d db
docker compose --profile tools run --rm migrate
```

After `down -v`, reapply the runtime-role passwords with `database_recovery.py set-role-password` ([Provisioning application-role credentials](DATABASE_RECOVERY.md#provisioning-application-role-credentials)) before starting a containerized API.

## 6. Reseed

1. The migrations recreate every schema object and the reference data they seed: lookups, built-in roles and capabilities. Nothing else is seeded automatically. No demo-data script is maintained.
2. With `DND_AI_DATABASE_URL` (or `DATABASE_URL`) exported, run `uv run python scripts/bootstrap_admin.py --login-name platform-admin --display-name "Platform Administrator"`, then activate the account ([Start locally](start-locally.md) step 4).
3. Recreate content through the application, for example by following [Create a world and run a session](../tutorials/first-campaign.md). Player characters created after the C13 cutover receive origins or stewardship under the new rules. Nothing is copied from the old database.

## 7. Verify

- `core.alembic_version` equals the repository head: `uv run alembic -c database/alembic.ini heads` reads only the scripts.
- `security.users` = 1 after the bootstrap.
- `character.characters`, `character.character_builds` and `campaign.campaigns` = 0 before new content is created.
- The local API's `/readyz` succeeds, and the administrator can sign in.

Record in the work register: the date, the database name and topology, the revision before and after, and the §3 counts. Record no content.
