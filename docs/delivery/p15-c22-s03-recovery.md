# P15-C22-S03: installation, migration and recovery

Evidence for [plan slice S03](p15-c22-release-verification-plan.md#c22-s03). Results here are database, command-line, API and scripted-browser evidence on disposable resources. They are not human, assistive-technology or owner-host evidence, and they do not discharge Phase 17 release recovery.

## 1. T01: fresh install, migrations and seed

Run 2026-12-13 for [T01](p15-c22-release-verification-plan.md#c22-s03-t01). Candidate **C22-RC31** `bff4a34c310d229d09eabf0e3ce68f9567c63b1e`, installed from a clean `git archive` of `11a14e1e78f114612528d7d8dd802966e57e7ee9`, whose executable paths are identical to the candidate's.

### 1.1 Environment

| Item | Value |
|---|---|
| Host | Windows 11 Home 10.0.26300 |
| Tools | PostgreSQL 18.4; Python 3.12.13; uv 0.11.32; Node 24.13.1; npm 11.8.0; Docker server 29.7.2; Compose 5.3.1; psycopg 3.3.4 |
| Dependencies | `uv sync --locked --extra dev` and `npm ci` in the export, both exit 0 |
| Compose path | New project `dnd-ai-s03-t01-20261213194726`, new volume; database on `127.0.0.1:55441`, container API on `127.0.0.1:8012`, host API on `127.0.0.1:8011`, portal dev server on `localhost:5183` |
| Native path | New task-owned cluster on `127.0.0.1:55440`, database `dnd_ai_s03` |
| Configuration | A new `.env` in the export, written from `.env.example` with generated values; `POSTGRES_PASSWORD` includes `@`, `:` and `%` |

A development-database container belonging to the owner was already running on port 5433. It and the existing volumes and images were not touched.

### 1.2 Migrations and seed (native cluster)

Before: no project role, no project schema, only `plpgsql`.

| Step | Result |
|---|---|
| `alembic upgrade head` | Exit 0, 167 revisions; current `166_self_manageable_conditions` |
| `alembic check` | No new upgrade operations (two existing SQLAlchemy warnings: table sort cycles and the `xid8` type) |
| `alembic downgrade base`, then `upgrade head` (the CI round trip) | Both exit 0; after the downgrade only `core.alembic_version` and no project role remained |
| Second `upgrade head` | Exit 0, no change; `alembic check` still clean |
| Seed rows before and after the round trip | Identical: 240 tables, 594 rows in 64 non-empty tables (uuid and timestamp columns excluded) |
| `tests/database/test_seed_idempotency.py` | 48 passed |
| 165 and 166 downgrade refusals (`test_temporary_hit_points_migration.py`, `test_self_manageable_conditions_migration.py`) | 7 passed |

The round trip is a schema test on a database holding only seeded rows. A downgrade does not bring back data that an earlier migration discarded, and 165 and 166 refuse to downgrade while their rows exist. Neither is a data rollback; [backup and restore](#2-t02-backup-and-restore) is the recovery path.

### 1.3 Compose install and application start

Following [start locally](../operations/start-locally.md) and [Development §3.6](../DEVELOPMENT.md#36-self-hosted-docker-compose):

| Step | Result |
|---|---|
| `docker compose up -d --wait db`; `--profile tools build migrate`; `run --rm migrate` | All exit 0; 167 revisions to 166 |
| Host `alembic current` and `alembic check` | `166_self_manageable_conditions`; clean |
| `database_recovery.py set-role-password --role app_read_write` | Complete |
| `database_recovery.py verify` | **PASS**: six roles with the expected login attributes, `migration_runner` in `migration_owner`, all 13 schemas, 240 relations, 199 functions and 3 types owned by `migration_owner`, `pgcrypto`, `pg_trgm` and `btree_gist` installed, head matches the repository. Login roles other than `app_read_write` have no password, as documented |
| `bootstrap_admin.py` with the documented `--login-name admin` | **Failed**, F-C22-044 |
| `bootstrap_admin.py --login-name platform-admin` (recorded deviation) | Exit 0, activation token issued and kept out of evidence; a second run was refused |
| Host API (`uvicorn`) and `npm run dev` | `/healthz` and `/readyz` 200; portal 200 |
| Activate and sign in, headless Chrome | Activation accepted; signed in; session reports system roles `admin` and `gm` |
| `docker compose up -d --wait api` | Healthy; `/healthz` and `/readyz` 200; production mode, connected as `app_read_write` |
| Sign-in against the container API | Login and session read 200 with the same roles. The request was sent directly with the allowed `Origin`; no reverse proxy or TLS was in front |

Host tools pointed at `localhost` were unusably slow (F-C22-045). The runs above used `127.0.0.1`.

The guide's host API connects with `DATABASE_URL`, the database superuser; only the container path runs as `app_read_write`.

### 1.4 Failures

This slice's records commit enters both in the [validation record](p15-c22-validation-record.md#3-findings-log) with their full fields and reruns:

- **F-C22-044:** the documented bootstrap command uses the reserved login name `admin` and ends in an uncaught `LoginNameFormatError`. No user is created.
- **F-C22-045:** on Windows, a host connection to `localhost` against the Compose database, published on `127.0.0.1` only, took 130 seconds (15 seconds with `connect_timeout=15`; 0.01 seconds by `127.0.0.1`).

## 2. T02: backup and restore

Run 2026-12-13 for [T02](p15-c22-release-verification-plan.md#c22-s03-t02) at **C22-RC31**, following [database recovery](../operations/DATABASE_RECOVERY.md). Tools: PostgreSQL 18.4 (`pg_dump` and `pg_restore` in the `db` containers; the host `pg_dump` 18.4 for the first copy), Compose 5.3.1.

### 2.1 Source

The S02 journey database `dnd_ai_t38` (guide walkthrough data, schema 166, last used at C22-RC31) on the S02 task cluster. It was only read: a content hash and `pg_dump -Fc`. That dump was loaded into a new project `dnd-ai-s03-src-20261213200510` with `restore --mode fresh`. All 240 application tables (3016 rows, 178 non-empty) matched the original by row count and content hash.

The journey data held no active deny, so two were added in the copy through `POST /api/campaigns/<id>/resource-grants` by the campaign owner, each a `campaign.view` deny for Player B: one on an NPC (Archivist Sella), one on Player B's own character (Tobin Reed). Persona reads were then taken from the source API, the API was stopped, and the database was hashed. Against the original, six tables differed, all from the sign-ins and the two grants.

### 2.2 Commands

`R` is `uv run python scripts/operations/database_recovery.py`, and `A` is `--project <project> --env-file <env> --compose-file compose.yaml`.

| Step | Command | Result |
|---|---|---|
| New projects | `docker compose ... -f compose.yaml up -d --wait db`, then `--profile tools build migrate` | Exit 0, after the environment-file deviation in 2.4 |
| Check the archive | `R validate-archive A --dump-file s02-t38.dump` | Exit 0 |
| Load the source | `R restore A --db-user postgres --db-name dnd_ai --dump-file s02-t38.dump --mode fresh --confirm-drop --confirm-restore` | `restore: complete` |
| Back up | `R backup A --db-user postgres --db-name dnd_ai --output drill.dump` | `backup: complete`, 2,329,920 bytes, SHA-256 `50a3fc7b173688520453155924ce4cb399db7a66e21ce66d11f9ec75b01305ef` |
| Restore into a second new project (`dnd-ai-s03-dst-20261213200510`) | the `restore` command above with `drill.dump` | `restore: complete` |
| Verify | `R verify A --db-user postgres --db-name dnd_ai --check ...` with source counts for worlds (2), entities (158), users (13) and resource grants (6), and the head | **PASS** |
| Credential | `R set-role-password --role app_read_write ...` | Complete |
| Tear down | `R teardown A --confirm-teardown`, both projects | Exit 0; containers and volumes gone |

### 2.3 Comparison of the restored database

| Invariant | Result |
|---|---|
| Row count and content hash of each of 240 tables | Identical to the source (3046 rows), taken before any API touched the target |
| Schema, ownership and privileges (`pg_dump --schema-only`, `\restrict` lines removed) | Identical, 37,655 lines including 591 `GRANT`/`REVOKE` statements |
| Database-level ACL (`pg_database.datacl`) | Identical; `migration_owner` keeps `CREATE` |
| Roles, ownership by kind, extensions, head | `verify` passed |
| `alembic current`, `alembic check` (host, by `127.0.0.1`) | `166_self_manageable_conditions`; no new upgrade operations |
| Application | Container API in production mode connected as `app_read_write` |
| Persona reads | 93 reads (GM 35, Player A 29, denied Player B 29): same statuses and bodies, except the per-request `correlation_id` in 19 refusal bodies |

The sample covers the session, campaign summary, clock, parties, sessions, quests, knowledge, world search and relationships, access overview, review queue, three characters and their sheets, and worlds. Player B's own character reads 404 under the deny in both databases.

The S02 copy did not answer a `character_id` deny with `campaign.view` (404). That is the documented shape: a whole-character deny is written under `entity_id`.

### 2.4 Deviations

- **F-C22-046:** the drill's documented environment file cannot run any Compose command. `up -d --wait db` failed with `required variable API_DATABASE_URL is missing a value`. Both projects used that file's four values plus the API variables.
- The target's database port was published afterwards, through `compose.override.yaml` on loopback, so the hashes and `alembic` could be read from the host. The restore itself ran with `-f compose.yaml` only.
- The source was built by loading a native `pg_dump`, not by running the journeys again in Compose.

### 2.5 Limits

This is one rehearsal on one host with test data, a few megabytes in size. It does not cover the owner's data or host, off-host copies, the existing-cluster mode, role bootstrap into a temporary database, a major-version cutover, or recovery time. It is not Phase 17's release recovery check. Passwords are not part of a dump, so restored accounts keep their password hashes, while database role passwords must be set again.

## 3. Corrections and focused rerun

| Task | Finding | Commit | Regression evidence |
|---|---|---|---|
| T03 | F-C22-044 | `7cacbd4d` (C22-RC32) | 4 cases failed before, passed after |
| T04 | F-C22-045 | `848f96c5` | 3 cases failed before, passed after |
| T05 | F-C22-046 | `ab459ea9` | 1 case failed before, passed after |

Rerun at `ab459ea9` from a clean export: 168 tests in the operator-documentation, config, compose-file and conftest-guard files passed; the restore drill ran with the environment file generated from the documented block, restoring `drill.dump` and passing `verify`; the bootstrap command read from start locally exited 0 in 0.7 seconds on a new database, and a second run was refused. All three disposable projects were torn down. The T01 bootstrap result was rerun for the script-path change; other T01 installation/migration rows and T02 carry to RC32 by their disjoint impact sets. T04/T05 changed documentation and tests only, leaving the RC32 executable tree unchanged.

## 4. Independent S03 review (Codex, 2026-12-13)

Reviewed baseline `11a14e1e78f114612528d7d8dd802966e57e7ee9` through records head `03c0e3fd194fec38fd2267392133a5c0c4c1fe49`, including T01–T05 and corrections F-C22-044–046. The executable candidate is C22-RC32, `7cacbd4dc81ef2114e868d31c1d02937219158f5`; migration head remains `166_self_manageable_conditions`. The exact scope, independent checks, evidence classification, individual dispositions and acceptance limits are in [validation record §3.22](p15-c22-validation-record.md#322-independent-review-of-s03-codex-2026-12-13).

The external bundle was available and its logs/artifacts support the implementer-reported rehearsal. Independent checks passed for the focused operator-documentation test file (8 tests), the config default test in a clean working directory (1 test), both table-hash artifact comparisons (240 tables each) and recursive persona-response comparison (93 reads; the 19 differences are only error `correlation_id` values). The rehearsal, restore and suites were not repeated; the dump and disposable environment files are not in the bundle. **S03: PASS WITH VERIFICATION LIMITS.** This does not establish owner-host deployment/recovery or Phase 17 release recovery, and does not satisfy V-GATE-03, S04 human/accessibility/AT work, Q3–Q5, S05-T01 DR-9 or owner acceptance. Next eligible work is S04-T01; this review did not start S04.
