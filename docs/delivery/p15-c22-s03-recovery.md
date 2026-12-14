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

Not yet run.
