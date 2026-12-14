# Development Guide

How to set up a working environment and make changes to this repository.

This document covers the **mechanics** — toolchain, layout, commands, and workflow. Design rules live in [DATABASE_CONVENTIONS.md](DATABASE_CONVENTIONS.md), [architecture/SYSTEM_ARCHITECTURE.md](architecture/SYSTEM_ARCHITECTURE.md), and [ENTITY_LIFECYCLE.md](ENTITY_LIFECYCLE.md). Use [current work register](delivery/work-register.md) for delivery status and [roadmap](delivery/roadmap.md) for future scope.

---

## Table of Contents

- [1. Toolchain](#1-toolchain)
- [2. Repository layout](#2-repository-layout)
- [3. Local setup](#3-local-setup) (including [§3.6 Self-hosted Docker Compose](#36-self-hosted-docker-compose))
- [4. Database and migrations](#4-database-and-migrations)
- [5. Bootstrap walkthrough](#5-bootstrap-walkthrough)
- [6. Testing](#6-testing)
- [7. Code quality](#7-code-quality)
- [8. Continuous integration](#8-continuous-integration)
- [9. Writing application code](#9-writing-application-code)
- [10. Definition of done](#10-definition-of-done)
- [11. Delivery verification and phase exit review](#11-delivery-verification-and-phase-exit-review)
- [12. Contribution and assistance](#12-contribution-and-assistance)

---

## 1. Toolchain

These are the project defaults. They are decisions, not suggestions — an implementer should use them rather than introduce an alternative. Changing one follows the convention-change process in [DATABASE_CONVENTIONS.md §37](DATABASE_CONVENTIONS.md#37-convention-change-process): propose, record the rationale, update this document in the same change.

| Concern | Choice | Notes |
|---|---|---|
| Language | **Python 3.12+** | Pin the exact version in `pyproject.toml` via `requires-python` |
| Packaging / env | **uv** | `uv.lock` is committed; `uv sync` is reproducible. `pip install -r requirements.txt` is generated from it only where a runtime needs it (e.g. the migration runner, per [PLAN.md §29.6 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/dedeae2/docs/PLAN.md#296-migration-execution-mechanism)) |
| Database driver | **psycopg 3** | Not psycopg2 |
| SQL toolkit | **SQLAlchemy 2.x Core** | Core, not the ORM. The domain model is class-table inheritance across bounded schemas with typed state tables; an ORM identity map fights that design more than it helps. Use `sqlalchemy.Table` metadata and explicit queries |
| Migrations | **Alembic** | Required by [DATABASE_CONVENTIONS.md §25.1](DATABASE_CONVENTIONS.md#251-migration-tool). Hand-written SQL inside revisions where a PostgreSQL feature is clearer than the DSL |
| Validation / DTOs | **Pydantic v2** | Command and query payloads at the API boundary |
| HTTP API | **FastAPI** | [Published operations and DTOs](api/operations.md) |
| Tests | **pytest** against a local/self-hosted PostgreSQL 18 server; CI repeats them against a disposable containerized PostgreSQL 18 instance | Per [delivery verification policy](#11-delivery-verification-and-phase-exit-review). Constraint and trigger behavior cannot be tested against SQLite or any other engine, so every layer below `tests/unit` needs a real PostgreSQL |
| Property tests | **Hypothesis** | For the cases in [PLAN.md §25.4 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/dedeae2/docs/PLAN.md#254-property-based-tests) |
| Lint + format | **ruff** | Both linting and formatting; no separate black/isort |
| Types | **mypy** | `strict` on `src/`; relaxed in tests |
| Development database | **PostgreSQL 18.x**, local install or `compose.yaml` | The default development and test target ([delivery verification policy](#11-delivery-verification-and-phase-exit-review), [ADR 0012](adr/0012-self-hosted-docker-deployment-and-ci-verification.md)). The major version must match everywhere it runs — see [DATABASE_CONVENTIONS.md §2.1](DATABASE_CONVENTIONS.md#21-supported-postgresql-version). Setup: [§3](#3-local-setup) |
| Self-hosted deployment | **Docker Compose** (`compose.yaml`, `Dockerfile`) | The supported deployment topology ([ADR 0012](adr/0012-self-hosted-docker-deployment-and-ci-verification.md)). One shared image for migrations today, API/worker/adapter once they exist |
| UI (`portal/`) | **React 19, TypeScript, Vite, React Router**; npm; Vitest/Testing Library; ESLint | Phase 13 browser portal. `package-lock.json` is committed; use `npm ci` for clean or automated installs. The older `ui/` directory is not the portal application and must not be adopted as the Phase 13 frontend. |
| Foundry module (`foundry-module/`) | **Plain ES modules, zero npm dependencies**; tests on Node's built-in test runner (`node --test`) | Phase 11 workstream 7. This is deliberately separate from the React portal toolchain: Foundry loads the module's native ES modules directly via `module.json`, so there is nothing to bundle or transpile. CI's `foundry-module-check` job runs its Node checks independently of the portal. |

---

## 2. Repository layout

Start in the component that owns the change.

| Location | Responsibility |
|---|---|
| [API](../src/dnd_ai/api/) | HTTP routing, authentication, authorization dependencies, serialization, request transactions, audit and idempotency infrastructure |
| [Commands](../src/dnd_ai/commands/) and [queries](../src/dnd_ai/queries/) | Business mutations and audience-filtered reads. AI and Foundry use the same application boundaries. |
| [Domain](../src/dnd_ai/domain/) | Domain rules, provider adapters, authorization decisions and context assembly. Selected modules read SQL. |
| [Persistence](../src/dnd_ai/persistence/) and [database](../database/) | SQLAlchemy Core table metadata, YAML seed loader, Alembic revisions with functions and triggers, versioned lookup seeds |
| [Portal](../portal/) and [Foundry](../foundry-module/) | Separate browser clients, tests and build/package toolchains |
| [Scripts](../scripts/), [workflow](../.github/workflows/ci.yml) and [Compose](../compose.yaml) | Operational commands, verification and deployable services |
| [Tests](../tests/) | Unit, database and scenario coverage |

### 2.1 Keep source and tests bounded by domain

Repository structure is also a context boundary. Do not keep adding unrelated domains or correction passes to a file merely because the file already exists.

The [table package](../src/dnd_ai/persistence/tables/) contains 16 domain modules (`ai`, `audit`, `campaign`, `characters`, `core`, `encounters`, `foundry_pairing`, `integration`, `interaction`, `items`, `knowledge`, `locations`, `narrative`, `relationships`, `rules`, `security`). `_shared.py` supplies the shared metadata and `__init__.py` imports the declarations and re-exports public names.

Requirements for that split:

- It is a mechanical refactor: no migration behavior, schema operation, revision identity, or chain topology changed, and no table/column name, constraint, comment, or server-default changed. One migration, `036_remaining_rule_content_immutability`, received a documentation-only fix as part of this split: its docstring's "See:" pointer to the test file covering it was updated from the deleted `test_phase4_remaining_issues.py` to its replacement, `test_immutable_identity.py` — no change to `upgrade()`, `downgrade()`, or any other migration behavior.
- All table declarations use the one `MetaData` instance from `_shared.py`. `tables/__init__.py` imports every domain module so Alembic still receives complete metadata, and it re-exports existing public names so current imports remain compatible.
- Cross-domain foreign keys remain schema-qualified strings. Domain modules must not import each other's table objects merely to declare a foreign key; this keeps import order acyclic.
- Add a focused metadata-completeness test that compares expected schema-qualified table names/public exports before and after the split, then require `alembic check` to prove no schema diff.
- Put a new table in the module that owns its PostgreSQL schema/domain. If a module becomes large enough that an unrelated task must scan past several separate concerns, split it again by a stable subdomain rather than by implementation phase.

Database tests follow the invariant they protect, not the phase or review pass that discovered them. **Done.** `test_phase4_corrections.py` and `test_phase4_remaining_issues.py` — the historical accretion points — were split without weakening any assertion into `test_session_chronology.py`, `test_ruleset_provenance.py`, `test_ruleset_version_consistency.py`, `test_immutable_identity.py`, `test_world_ruleset_dependency_and_concurrency.py`, `test_character_language_integrity.py`, and `test_metadata_server_defaults.py` (366 tests collected before and after). Two small cross-topic helpers (`make_bare_ruleset`, `current_ruleset_version_id`) moved to `tests/factories.py` rather than being copied into every file that needed them; per-file fixtures small enough not to be worth sharing (for example each topic file's own `world_id`) were duplicated instead, consistent with the "large fixture block" threshold below.

New closeout tests go directly into the stable topic file. A temporary phase-named test file is allowed while a register is open, but closing the register includes distributing those tests by invariant and removing the temporary file. Historical verification documents record why a test exists; the active test filename records what it protects.

---

## 3. Local setup

Per [delivery verification policy](#11-delivery-verification-and-phase-exit-review) and [ADR 0012](adr/0012-self-hosted-docker-deployment-and-ci-verification.md), development runs against a **local or self-hosted PostgreSQL 18 server**. No AWS account, no credentials, and no network are needed for schema or application work — CI verifies the same work against a disposable containerized PostgreSQL 18 instance when you push ([§8](#8-continuous-integration)).

### 3.1 PostgreSQL

Install PostgreSQL **18.x** — the version this project pins everywhere ([DATABASE_CONVENTIONS.md §2.1](DATABASE_CONVENTIONS.md#21-supported-postgresql-version)). A different major version is a setup defect: it produces green local runs that fail CI.

Two ways to get it, pick one:

| Option | How |
|---|---|
| `compose.yaml` (recommended) | `docker compose up -d db` — starts PostgreSQL 18.4 with persistent storage, no local install needed. See [§3.6](#36-self-hosted-docker-compose) |
| Native install | Windows: [EDB installer](https://www.postgresql.org/download/windows/), or `winget install PostgreSQL.PostgreSQL.18` (installs as the `postgresql-x64-18` service, started automatically). macOS: `brew install postgresql@18 && brew services start postgresql@18`. Linux: [PGDG apt/yum repository](https://www.postgresql.org/download/), then `postgresql-18` |

Confirm the server is up and on the right version before going further:

```bash
psql --version                  # must report 18.x
pg_isready                      # must report "accepting connections"
```

### 3.2 Database and superuser

The project's own roles (`migration_owner`, `app_read_write`, and the rest) are created **by the `001_bootstrap` migration**, not by hand — that is what keeps local and `dev` in agreement ([PLAN.md §29.9 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/dedeae2/docs/PLAN.md#299-shared-dev-verification-mechanism-ci)). All you create manually is the database and a connecting superuser for the migrations to run as, standing in for the RDS master user.

```bash
# `postgres` superuser already exists from the install; use it directly, or
# create a named one if you prefer not to.
createdb -U postgres dnd_ai
```

On Windows the client tools are not on `PATH` by default; either add `C:\Program Files\PostgreSQL\18\bin` to it or invoke them by full path.

> The bootstrap revision issues `GRANT rds_iam` only when that role exists, so it is a no-op locally — `rds_iam` is an RDS-managed role with no local equivalent. This is deliberate and is one of the few places the two targets legitimately differ; see [ADR 0009](adr/0009-separate-owning-role-from-login-roles.md) for why that grant is conditional at all.

### 3.3 Toolchain and environment

```bash
# Install uv: https://docs.astral.sh/uv/getting-started/installation/
uv sync --locked --extra dev

# On a fresh checkout, then configure private connection settings.
cp .env.example .env
```

`DATABASE_URL` should name the local superuser connection — the migrations `SET ROLE migration_owner` themselves:

```
DATABASE_URL=postgresql+psycopg://postgres:<encoded-password>@127.0.0.1:5432/dnd_ai
```

No `sslmode=require` locally: a stock local server has no TLS configured, whereas `dev` enforces SSL and rejects a plain connection outright (`FATAL: no pg_hba.conf entry for host "...", ... no encryption`) — that asymmetry is the single most common surprise when you do connect to `dev`. On earlier RDS PostgreSQL versions this showed up as an `rds.force_ssl` parameter; as of the PostgreSQL 18 replacement ([POSTGRES18_UPGRADE_PLAN.md (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/POSTGRES18_UPGRADE_PLAN.md)) that GUC no longer exists at all (confirmed absent from `pg_settings`) — enforcement moved to `pg_hba.conf`, verified directly rather than by parameter inspection.

The bare `DATABASE_URL` above is what Alembic, pytest, and CI read directly. The application itself (`src/dnd_ai/api/`, via `src/dnd_ai/config.py`) has its own, separate configuration source rule, summarized here and stated in full in that module's docstring and in `.env.example`: locally/in tests it accepts `DND_AI_DATABASE_URL`, falls back to the same unprefixed `DATABASE_URL` as a compatibility alias, and finally a hardcoded local-dev default — but in production (`DND_AI_ENVIRONMENT=production`, selected *only* by the real process/deployment environment, checked before `.env` is even considered) it never loads `.env` at all and requires `DND_AI_DATABASE_URL` explicitly, as a real environment variable or a mounted secret file named `dnd_ai_database_url` (docs/operations/deployment.md). `.env` cannot select production either: if the real environment doesn't already say `production`, `.env` does get loaded, but if it turns out to set `DND_AI_ENVIRONMENT=production` itself, that fails startup outright rather than silently promoting the process. Other `DND_AI_*`-prefixed variables — `DND_AI_TEST_DATABASE_URL`, `DND_AI_CI_DB_NAME` (§8, tests/conftest.py), `DND_AI_SEEDS_DIR` (seed loading) — share the namespace but belong to those other subsystems, not to `Settings`; `config.py` keeps an explicit allowlist for them rather than accepting every `DND_AI_*` name.

#### Portal toolchain

The Phase 13 portal is a separate npm project under `portal/`. Install the
locked dependencies and start Vite from the repository root:

```bash
cd portal
npm ci
npm run dev
```

Vite serves the development portal at `http://localhost:5173`. Its
`vite.config.ts` proxies relative `/api/*` and `/auth/*` requests to FastAPI at
`http://localhost:8000`, preserving the production same-origin URL contract.
The portal uses live backend reads and writes. Vite strips the leading `/api` and passes `/auth` unchanged.

Use `npm install` only when intentionally changing dependencies and updating
`package-lock.json`. The portal's focused checks are:

```bash
npm test
npm run lint
npm run build
```

`npm run build` performs the TypeScript project build before Vite and writes
generated output to `portal/dist/`. See `portal/README.md` for the current route
map, source organization, authentication boundary, and Phase 13A learning
checkpoints.

### 3.4 Verify

```bash
uv run alembic -c database/alembic.ini upgrade head
uv run alembic -c database/alembic.ini current

uv run pytest tests/unit           # no database
uv run pytest tests/database       # against your local server
```

`tests/database` and `tests/scenario` create their own throwaway database per session and drop it afterward ([§6](#6-testing)), so the `dnd_ai` database you just created is for manual inspection with `psql`, not what the suite uses.

Your local server is **disposable** — it holds nothing that isn't reproducible from migrations plus seeds, and it is not backed up. Destructive reset tooling is allowed here and only here, per [DATABASE_CONVENTIONS.md §25.3](DATABASE_CONVENTIONS.md#253-no-destructive-initialization-scripts) — never write a `DROP ... CASCADE` reset script that could target a persistent environment.

### 3.5 Connecting to AWS `dev` (optional, no longer required)

AWS RDS is an optional, no-longer-CI-verified path ([ADR 0012](adr/0012-self-hosted-docker-deployment-and-ci-verification.md)) — you need this only if you have deployed the Terraform under `terraform/` yourself and want to reproduce a failure against it or inspect it directly. Setup is [optional AWS setup](operations/optional-aws.md#2-prerequisites). `dev`, if deployed, is publicly reachable but gated by a security-group rule scoped to your current IP, opened and closed around your work rather than left standing ([PLAN.md §30.9 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#309-shared-dev-verification-mechanism-historical-superseded-as-cis-mechanism-by-adr-0012)):

```bash
scripts/aws-db-allow-my-ip.sh open    # authorizes your current IP on the dev security group
# ... point DATABASE_URL at the dev endpoint (note sslmode=require) and work ...
scripts/aws-db-allow-my-ip.sh close   # revokes it — nothing does this automatically
```

Leaving that rule open is the failure mode to watch for; close it in the same session you opened it.

### 3.6 Self-hosted Docker Compose

`compose.yaml` at the repository root is the officially supported way to run PostgreSQL for both everyday development and a real self-hosted deployment ([ADR 0012](adr/0012-self-hosted-docker-deployment-and-ci-verification.md)). It needs only Docker — no PostgreSQL install, no AWS account.

**Required setup — `compose.yaml` will not start (`up`), run migrations, or start the API without it:**

```bash
cp .env.example .env
# edit .env: uncomment POSTGRES_PASSWORD and set a real value, then set
# MIGRATION_DATABASE_URL, APP_READ_WRITE_PASSWORD, API_DATABASE_URL,
# API_LOCAL_SESSION_ALLOWED_ORIGINS, and DATABASE_URL's password segments
# to match it. API_OIDC_ISSUER/API_OIDC_AUDIENCE/API_OIDC_JWKS_URL are
# optional external-bearer-token compatibility, not required for local
# application login — see the "OIDC bearer-token compatibility (optional)"
# section of .env.example.
```

There is deliberately **no fallback password or configuration value** anywhere in `compose.yaml` — not even for local development — so nothing in this repository ships a working default credential, and nothing lets the `api` service start without its required local-session Origin allowlist or runtime database role (or, per the correction below, with database-superuser privileges). `docker compose up` fails immediately with a clear message if `POSTGRES_PASSWORD` isn't set, rather than silently starting with a guessable one; `docker compose --profile tools run --rm migrate` and `docker compose up -d api` likewise refuse to run without `MIGRATION_DATABASE_URL`/`API_DATABASE_URL` respectively. Settings must be kept in sync by hand — nothing derives one from another:

- `POSTGRES_PASSWORD` — read by `docker compose` to initialize PostgreSQL.
- `MIGRATION_DATABASE_URL` — the complete SQLAlchemy URL the `migrate` service connects with, addressing `db` (the compose service name) over the compose-internal network.
- `APP_READ_WRITE_PASSWORD`/`API_DATABASE_URL` — `api` connects to PostgreSQL as **`app_read_write`**, the DML-only login role `001_bootstrap` creates (`docs/DATABASE_CONVENTIONS.md` §27.1, ADR 0009) — never `postgres`, `migration_runner`, or `migration_owner`. This is a production security boundary, not an interim convenience: `app_read_write` holds `SELECT`/`INSERT`/`UPDATE`/`DELETE` on application tables only — no schema DDL, no role management, no membership in `migration_owner`, not a superuser, not a schema owner, no `CREATEDB`/`CREATEROLE`/`BYPASSRLS`. `001_bootstrap` creates the role with no password, so it cannot authenticate until you provision one — see "Provisioning the `app_read_write` credential" below — then build `API_DATABASE_URL` from that password yourself, the same percent-encoding rule as `MIGRATION_DATABASE_URL`.
- `API_OIDC_ISSUER`/`API_OIDC_AUDIENCE`/`API_OIDC_JWKS_URL` — **optional** external OIDC bearer-token compatibility, all-or-nothing (set all three, or leave all three unset — a partial configuration fails startup). Local application authentication (below) is the platform's primary login path and needs none of the three. If you do set them, `compose.yaml` runs `api` with `DND_AI_ENVIRONMENT=production` unconditionally (a fixed value in `compose.yaml` itself — this file is the self-hosted/production deployment topology, not a "local" convenience default), so `dnd_ai.config.Settings` additionally requires the issuer and JWKS URL to be absolute, credential-free, fragment-free **HTTPS** URLs with a host, and the audience to be non-empty with no leading/trailing whitespace — see `.env.example`'s "OIDC bearer-token compatibility" section for the full rule and why running the API directly on the host (outside Docker) is different.
- `API_LOCAL_SESSION_ALLOWED_ORIGINS` (Phase 11R workstream A/B) — required with no fallback: local application authentication is the platform's primary, always-on login path (never behind a feature flag the way Foundry integration is), so `api` needs the exact-origin allowlist a cookie-authenticated, state-changing request's `Origin` header is checked against (docs/PLAN.md §23.4) regardless of whether OIDC bearer compatibility is also configured — see `.env.example`'s "Local authentication" section.
- `DATABASE_URL` — read by the application/tests running on the host, addressing `127.0.0.1` (reachable only via `compose.override.yaml`'s port — see below). Use `127.0.0.1`, not `localhost`: Compose publishes the port on IPv4 loopback only, and on Windows a `localhost` connection can wait about two minutes before it falls back. This one still authenticates as `postgres` — it is the admin/test connection developers and CI use directly, unrelated to what the containerized `api` service connects as.
- `API_FEATURE_FOUNDRY_INTEGRATION`/`API_FOUNDRY_ALLOWED_ORIGINS` — optional, with safe (off/empty) defaults if left unset, unlike the settings above. Only needed if this deployment serves the FoundryVTT module from a separate browser origin (`docs/operations/deployment.md`); see `.env.example`'s "Foundry CORS" section for the full rule, including why turning the feature flag on then requires the allowlist too.

`MIGRATION_DATABASE_URL` and `DATABASE_URL` are not assembled from `POSTGRES_USER`/`POSTGRES_PASSWORD`/`POSTGRES_DB` by Compose interpolation — that would be plain string substitution, not a URL encoder, and would silently break for a password containing characters that are special in a URL (`@ : / ? # [ ] %` and similar). Build each URL yourself and percent-encode the password segment if it needs one (Python: `urllib.parse.quote(password, safe="")`) — see `.env.example` for a worked example.

**Start and stop:**

```bash
docker compose up -d db      # start PostgreSQL 18.4 in the background
docker compose ps            # check status/health
docker compose down          # stop; data persists in the dnd_ai_pgdata volume
docker compose down -v       # stop and delete the data volume — destructive, confirm first
```

Plain `docker compose` commands with no `-f` flags auto-load `compose.override.yaml` alongside `compose.yaml`, which publishes PostgreSQL on `127.0.0.1:5432` — convenient for connecting a local `psql`/GUI client. **The base `compose.yaml` alone publishes no host port at all**, by design: a self-hosted deployment run explicitly as `docker compose -f compose.yaml up -d db` (bypassing the override) exposes nothing beyond the Docker network, which is what `compose.ci.yaml`'s CI usage and any real external-facing deployment should build from. If you need real external access to a self-hosted database, add your own deliberate, reviewed port mapping (and firewall rules) rather than reusing `compose.override.yaml`'s convenience default.

**Configuration** is environment-variable driven, with no committed secrets — copy `.env.example` to `.env` and adjust, or export the variables directly:

| Variable | Default | Purpose |
|---|---|---|
| `POSTGRES_USER` | `postgres` | Superuser the migrations connect and `SET ROLE migration_owner` as |
| `POSTGRES_PASSWORD` | *(none — required)* | No fallback; `docker compose up` refuses to start without it. Any value is fine, including one containing URL-special characters — Compose passes it to PostgreSQL directly, it is not embedded in a URL here |
| `POSTGRES_DB` | `dnd_ai` | Database name |
| `POSTGRES_PORT` | `5432` | Host port PostgreSQL is published on — only takes effect via `compose.override.yaml` (local development); the base topology publishes nothing |
| `MIGRATION_DATABASE_URL` | *(none — required for `migrate`)* | The complete SQLAlchemy URL the `migrate` service connects with (host `db`, not `localhost`) — see the required-setup note above for why this is a separate variable, not derived from the three above |
| `APP_READ_WRITE_PASSWORD` | *(none — required to provision `app_read_write`)* | Read only by `set-role-password` (below), from this shell's own environment — never by Compose or the application |
| `API_DATABASE_URL` | *(none — required for `api`)* | The complete SQLAlchemy URL the `api` service connects with (host `db`, not `localhost`) — MUST authenticate as `app_read_write`, never `postgres`/`migration_runner`/`migration_owner` |
| `API_OIDC_ISSUER` | *(blank — optional)* | Optional external-bearer-token compatibility: the `api` service's OIDC issuer URL, if set must be absolute HTTPS with a host, no embedded credentials, no fragment (`api` always runs with `DND_AI_ENVIRONMENT=production`); set together with `API_OIDC_AUDIENCE`/`API_OIDC_JWKS_URL` or leave all three blank |
| `API_OIDC_AUDIENCE` | *(blank — optional)* | Optional: the `api` service's expected token audience — non-empty, no leading/trailing whitespace, if set |
| `API_OIDC_JWKS_URL` | *(blank — optional)* | Optional: the `api` service's JWKS endpoint — same HTTPS/host/no-credentials/no-fragment rule as `API_OIDC_ISSUER`, if set |
| `API_LOCAL_SESSION_ALLOWED_ORIGINS` | *(none — required for `api`)* | The exact-origin allowlist for cookie-authenticated local-session requests (Phase 11R workstream A/B) — HTTPS required, same shape as `API_FOUNDRY_ALLOWED_ORIGINS` below but with no feature flag and no safe unset default |
| `API_PORT` | `8000` | Host port the API is published on — only takes effect via `compose.override.yaml` (local development); the base topology publishes nothing |

**Running migrations** against the composed database:

```bash
docker compose --profile tools run --rm migrate
```

This builds the same `Dockerfile` image the `api` service (and any future worker/adapter service) shares and runs `alembic -c database/alembic.ini upgrade head` against `db` over the compose-internal network — it needs no published host port. It is not started by plain `docker compose up` — `profiles: ["tools"]` keeps it a deliberate one-off action, not a standing service. This is also what creates all six roles from `001_bootstrap` (§27.1), including `app_read_write` — with no password set yet.

**Provisioning the `app_read_write` credential** — required after `migrate`, before `docker compose up -d api`:

```bash
# Supply APP_READ_WRITE_PASSWORD privately in the environment of this command.
uv run python scripts/operations/database_recovery.py set-role-password \
  --role app_read_write --password-env-var APP_READ_WRITE_PASSWORD \
  --project dnd_ai --env-file .env --compose-file compose.yaml
```

`app_read_write` is created with no password by `001_bootstrap` — password authentication is refused until this step runs. `set-role-password` reads the new password from `--password-env-var` (a variable already set in *this* process's own shell — never accepted as a `--password` flag, which would leave it visible in `ps`/`docker top`/shell history for as long as the command runs) or `--password-file` (a mounted secret), escapes it as a SQL literal in-process, and sends it to `psql` only over stdin — never a command-line argument, never printed by this script or by Compose. `--role` accepts only the five real LOGIN roles (never `migration_owner`, which is `NOLOGIN` by design). The `ALTER ROLE ... PASSWORD` this issues is idempotent: rerunning it with a new value simply rotates the password, so this is also the rotation path — migration and application credentials stay independently rotatable because they are always two different roles with two different passwords. Once it succeeds, build `API_DATABASE_URL` yourself from the same password (percent-encoded, the same rule `MIGRATION_DATABASE_URL` already follows) and set it in `.env`, then confirm the password actually took before starting `api`:

```bash
uv run python scripts/operations/database_recovery.py verify-roles \
  --project dnd_ai --env-file .env --compose-file compose.yaml
```

This needs only the already-running `db` container (no image build, no application database touched). Its report includes one line per LOGIN role confirming a password is actually set; confirm `app_read_write`'s before proceeding to `docker compose up -d api`. Running the API before this step doesn't create a security hole (password auth still fails closed — the container just can't reach the database at all, so every DB-touching request fails), but it is a functional footgun this sequence, and `verify-roles`' automated check, both exist to prevent.

**Running the API** under Uvicorn, in the same container image:

```bash
docker compose up -d api      # dev: also publishes 127.0.0.1:8000 via the override
```

Unlike `migrate`, `api` is a standing service with no `profiles:` restriction, so plain `docker compose up` (no service name) starts it alongside `db` — but see the required ordering above: `migrate` and `set-role-password` must both have already succeeded, since Compose's own `depends_on` has no equivalent mechanism for a `profiles: ["tools"]` one-off job or a step external to Compose entirely. It reaches `db` over the compose-internal network — no published host port in the base `compose.yaml`, same as `migrate` — authenticating as `app_read_write` (never `postgres`/`migration_runner`/`migration_owner` — see the `APP_READ_WRITE_PASSWORD`/`API_DATABASE_URL` note above; this is a production security boundary, not a documented "future hardening" item). This is enforced by the process itself, not only by this documentation or by `compose.yaml`'s own required-variable interpolation: `dnd_ai.config.Settings` refuses to start if `API_DATABASE_URL` doesn't parse to the `app_read_write` username, and `dnd_ai.api.app`'s lifespan startup separately opens a real connection and confirms `session_user`/`current_user` both actually are `app_read_write` before the container can ever report healthy — so a stale `postgres`/`migration_runner` URL now fails the container outright at startup instead of silently starting with the wrong privileges. Its container `HEALTHCHECK` polls `/healthz` (process liveness only, deliberately database-independent; see `dnd_ai.api.app`'s own docstring) so `docker compose up --wait`/`docker compose ps` report process liveness — it does not, and cannot, detect a missing `app_read_write` password, which is exactly why `verify-roles` is a separate, required step rather than something the healthcheck alone catches. `compose.override.yaml` additionally publishes `api` on `127.0.0.1:${API_PORT:-8000}` for local development, mirroring `db`'s own override; a real self-hosted deployment reaches it only through a reverse proxy instead (not yet built — [§32 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#32-local-production-deployment-plan), Phase 14).

`api` runs with `DND_AI_ENVIRONMENT=production` in Compose, but that does not make external OIDC mandatory. Local cookie-session authentication works independently of OIDC and uses the required `API_LOCAL_SESSION_ALLOWED_ORIGINS` allowlist and the `app_read_write` database role described above. External OIDC bearer-token compatibility is optional in every environment: leave `API_OIDC_ISSUER`, `API_OIDC_AUDIENCE` and `API_OIDC_JWKS_URL` all unset, or configure all three together; a partial configuration fails startup. When configured in production mode, the issuer and JWKS URL must be absolute HTTPS URLs with a host and no embedded credentials or fragment, and the audience must be non-empty with no leading or trailing whitespace. These requirements are enforced by `dnd_ai.config.Settings` and match `.env.example`.

Running the test suite or `uv run alembic` from the host against the composed database works the same way it does against a native install — point `DATABASE_URL` at `postgresql+psycopg://postgres:<your POSTGRES_PASSWORD>@127.0.0.1:5432/dnd_ai` (this needs `compose.override.yaml`'s port, i.e. plain `docker compose up -d db` with no `-f` flags) and follow [§3.4](#34-verify).

**Backup and upgrade responsibilities.** Unlike the disposable local server described in [§3.4](#34-verify), a self-hosted deployment's `dnd_ai_pgdata` volume is expected to hold real, non-reproducible data, and nothing here backs it up automatically — that is the self-hosting operator's responsibility, unlike the AWS RDS path's automated backups ([optional aws §1](operations/optional-aws.md#1-current-state)).

Backup, restore, role bootstrap, verification, and teardown all run through one production tool, **`scripts/operations/database_recovery.py`**, rather than hand-duplicated Bash/PowerShell command blocks — that duplication is exactly what caused flags, environment files, and variable names to drift across past revisions of this section. The script distinguishes three safety levels rather than making a single blanket "read-only" claim:

- **static** — argument/file/Compose-configuration validation. No container needs to be running; nothing is created.
- **docker-ephemeral** — `exec`/`cp` against an already-running `db` container, or (for the migration-target check only) a genuinely new one-off `migrate` container, whose image must already be built — this script never lets that check silently trigger a build. None of this creates, drops, or modifies any PostgreSQL database, role, or volume.
- **destructive** — force-drop/recreate/restore, real migrations, or `down -v`. Always gated behind an explicit `--confirm-*` flag, checked before any subprocess runs — static or docker-ephemeral — so a missing flag leaves everything untouched.

`restore` and `bootstrap-roles` always run their static and docker-ephemeral preflight checks before anything destructive, and refuse to proceed — leaving the target application database untouched — if any check fails. The standalone `preflight` (with `--level static|docker`) and `validate-archive` commands expose those same checks independently of any mutation — except for `preflight --for bootstrap-roles`, which is necessarily an incomplete subset, since its active migration-target check needs a database that doesn't exist until `bootstrap-roles` itself creates it (see the dedicated guide). Published `db` host ports fail preflight by default (`compose.yaml` alone, without `compose.override.yaml`, publishes none); `--allow-published-db-port` acknowledges a deliberate exception and always reports a public (non-loopback) binding loudly.

`verify` has no `--confirm-*` flag and never runs migrations, unconditionally, and every check it runs stays within its own `--project`/`--compose-file` and its running `db` service: the cluster-wide role check queries that cluster's `postgres` maintenance database (roles aren't per-database), and every application-database check — including the migration-head check — queries `--db-name`; it never consults `MIGRATION_DATABASE_URL` or touches the `migrate` service. Its migration-head check proves the selected database's recorded revision(s) genuinely equal the migration scripts' current head(s), not merely that `core.alembic_version` is readable, and rejects a database with zero, duplicate, unknown, or malformed revision rows rather than risk a false pass. It deliberately does not shell out to `alembic current --check-heads`: that command loads `database/migrations/env.py`, whose `run_migrations_online()` unconditionally creates and commits the `core` schema — real mutation Alembic's own `dont_mutate=True` does not suppress. Instead it computes repository heads and known revisions entirely locally (Alembic's `ScriptDirectory`, no subprocess, no env.py) and reads the selected database's revisions as a single fixed JSON query, parsed exactly rather than reduced to a lossy set (see the dedicated guide).

**Full operator documentation — including every command invocation, the isolated restore drill, role bootstrap, major-version adoption/cutover, and cleanup/exit-status semantics — lives in [docs/operations/DATABASE_RECOVERY.md](operations/DATABASE_RECOVERY.md).** That document is authoritative for operational invocation; run `uv run python scripts/operations/database_recovery.py <command> --help` for the full flag reference. This section stays a summary so the two never diverge — do not duplicate full command blocks back into it.

**Delivery status:** the self-hosted database recovery implementation is accepted. Do not keep reopening it for hypothetical parser or wording edge cases. The remaining obligation is operational evidence: periodically run the documented disposable backup -> restore -> verify drill with representative business-data checks. Reopen the implementation only for a reproduced defect, a deployment-topology change, or a PostgreSQL/Compose major-version change.

---

## 4. Database and migrations

### Alembic configuration

Two settings are non-obvious and must be right, because this project puts **no tables in `public`** ([DATABASE_CONVENTIONS.md §3.1](DATABASE_CONVENTIONS.md#31-public-schema)):

- `version_table_schema` — put Alembic's own version table somewhere deliberate (`core` is reasonable), not `public`.
- `include_schemas=True` in `context.configure(...)`, so autogenerate sees all thirteen bounded schemas.

Autogenerate is a starting point, never the final artifact. It does not reliably produce partial unique indexes, check constraints, triggers, comments, or the class-table inheritance patterns this schema depends on. Always read and edit the generated revision.

### Writing a revision

```bash
uv run alembic -c database/alembic.ini revision -m "create core entities and entity types"
```

Every revision must contain what [DATABASE_CONVENTIONS.md §25.2](DATABASE_CONVENTIONS.md#252-migration-files) requires — purpose, forward migration, development rollback where feasible, data implications, locking considerations. Put those in the module docstring, not a commit message.

Additional rules that bite in this schema specifically:

- **Schema-qualify everything.** `REFERENCES core.entities(entity_id)`, never `REFERENCES entities(entity_id)` (§3.2).
- **Add table and column comments** in the same revision that creates the object (§31).
- **Index every foreign key** (§19.1) with the naming scheme in §19.2.
- **Subtype tables take the parent UUID as their primary key** — no new UUID per level (§7.3).

### Running

```bash
uv run alembic -c database/alembic.ini upgrade head
uv run alembic -c database/alembic.ini downgrade -1     # verify rollback before committing
uv run alembic -c database/alembic.ini history --verbose
```

The downgrade round trip is cheap now that it runs locally, so run it every time rather than saving it for a phase close — Phase 1's downgrade was broken for weeks while looking fine. `scripts/verify.sh migration-round-trip --confirm-destructive` wraps the full `downgrade base` / `upgrade head` cycle ([§7](#7-code-quality)).

Against a self-hosted `compose.yaml` database, run `docker compose --profile tools run --rm migrate` ([§3.6](#36-self-hosted-docker-compose)). Against the optional AWS `dev` path, migrations run against a disposable containerized database in CI on every push and are no longer routinely run against `dev` itself; to run them there by hand anyway, use the session-scoped ingress workflow in [§3.5](#35-connecting-to-aws-dev-optional-no-longer-required). `staging` and `prod`, if ever stood up, remain private and would use the one-off migration task described in [PLAN.md §30.6 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#306-migration-execution-mechanism) — unbuilt, optional planning material.

---

## 5. Bootstrap walkthrough

This walkthrough explains the repository's database bootstrap and the checks that keep a new PostgreSQL instance consistent with development and CI.

This section is kept as the reference for how the database bootstrap is put together, because every later phase builds on it.

Its exit criteria were: an empty database can be created reproducibly, migrations run up and down in development, schema validation runs in CI, and a migration can be applied end-to-end against deployed AWS RDS using only Terraform-managed infrastructure.

Concretely, in order:

1. **Project skeleton** — `pyproject.toml` with the tools from §1, `uv.lock`, ruff/mypy/pytest configuration, `src/dnd_ai/` package root.
2. **Alembic scaffold** — `database/alembic.ini` and `database/migrations/`, configured per §4 above. Connection URL read from the environment, never hardcoded.
3. **The bootstrap revision** — the first revision, containing everything in [PLAN.md §29.5 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/dedeae2/docs/PLAN.md#295-database-role-schema-and-extension-bootstrap):
   - `CREATE EXTENSION IF NOT EXISTS pgcrypto;` and `pg_trgm` (`btree_gist` is added by the Phase 3 revision that first needs it; `vector` is deferred)
   - all thirteen schemas from [PLAN.md §3 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#3-postgresql-schema-organization)
   - `REVOKE CREATE ON SCHEMA public FROM PUBLIC;`
   - the six database roles from [DATABASE_CONVENTIONS.md §27.1](DATABASE_CONVENTIONS.md#271-database-roles): `migration_owner` created `NOLOGIN` and never granted `rds_iam`, the five login roles created `WITH LOGIN` and granted `rds_iam`

   It must be idempotent and re-runnable. Treat it as a revision, not an untracked script, so it is versioned like everything else.
4. **Shared domains** — `core.rating_1_10`, `core.percentage_0_100`, `core.nonnegative_integer` per [PLAN.md §4.2 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#42-shared-domains).
5. **Seed infrastructure** — the mechanism for idempotent lookup seeding (§25.4), not yet the seed content.
6. **CI workflow** — at the time, `.github/workflows/ci.yml`'s `aws-verification` job plus `terraform/modules/github_actions_ci` for the OIDC role it assumed. Both are historical: CI now verifies against containerized PostgreSQL (see §8 below), and that Terraform module was removed ([ADR 0012](adr/0012-self-hosted-docker-deployment-and-ci-verification.md)).
7. **`dev` deployed and reachable** — `terraform/environments/dev` applied, with migrations run against the live instance per [PLAN.md §30.9 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#309-shared-dev-verification-mechanism-historical-superseded-as-cis-mechanism-by-adr-0012).

Steps 1–6 needed no AWS access at all, and under [ADR 0011](adr/0011-local-first-development-aws-verified-delivery.md) (in effect at the time) neither did verifying them: migrations and the test suite ran against a local PostgreSQL 18 server ([§3](#3-local-setup)), with CI proving the same against `dev`. Step 7 was the exception and was inherently an AWS task at the time. *(When this walkthrough was written, every step's verification went directly against `dev`; see [delivery verification policy](#11-delivery-verification-and-phase-exit-review) for current policy — CI no longer touches AWS at all, per [ADR 0012](adr/0012-self-hosted-docker-deployment-and-ci-verification.md).)*

> **What actually closed the AWS exit criterion (historical).** This step originally read "Migration runner — `terraform/modules/db_migration_runner/`". That module was never built and turned out not to be needed: `dev` was directly reachable via the session-scoped ingress mechanism in [§30.9 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#309-shared-dev-verification-mechanism-historical-superseded-as-cis-mechanism-by-adr-0012), so migrations ran against it the same way they ran anywhere else, and CI did the same with an OIDC-assumed role. The SSM-based runner in [PLAN.md §30.6 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#306-migration-execution-mechanism) remains documented, optional planning material for `staging`/`prod` on AWS, unbuilt and not on the critical path since self-hosted Docker Compose became the default deployment topology.

---

## 6. Testing

Three layers, matching [testing strategy](#6-testing) and [DATABASE_CONVENTIONS.md §32](DATABASE_CONVENTIONS.md#32-testing-conventions):

| Layer | Location | Database | Purpose |
|---|---|---|---|
| Unit | `tests/unit/` | none | Pure logic — rules calculations, policy decisions, validation |
| Database | `tests/database/` | Local/self-hosted PostgreSQL 18 (ephemeral database per run); disposable containerized PostgreSQL 18 in CI | Constraints, triggers, subtype consistency, same-world invariants, state uniqueness, branch behavior |
| Scenario | `tests/scenario/` | Local/self-hosted PostgreSQL 18 (ephemeral database per run); disposable containerized PostgreSQL 18 in CI | Cross-domain flows, ultimately the full acceptance scenario in [testing strategy](#6-testing) |
| Portal | `portal/src/**/*.test.tsx` | none | Focused Vitest/jsdom and Testing Library coverage for meaningful routing, state, and authorization-presentation behavior; run from `portal/` with `npm test` |

Database and scenario tests create a throwaway database per test session — `dnd_ai_test_<run-id>` — migrate it to head, run, and drop it. That is the same mechanism against either target, which is what lets the identical suite run locally and in CI with nothing skipped or conditionally disabled on either ([delivery verification policy](#11-delivery-verification-and-phase-exit-review), [ADR 0012](adr/0012-self-hosted-docker-deployment-and-ci-verification.md)).

```bash
uv run pytest                    # everything, against your local server
uv run pytest tests/unit         # fast loop, no database at all
uv run pytest tests/database -x  # local server, see §3
```

**Your local/self-hosted server and CI's container must stay in agreement.** Same PostgreSQL major version, same extensions, same six bootstrap roles. When they drift, the symptom is a green local run and a red CI run — and per [delivery verification policy](#11-delivery-verification-and-phase-exit-review), CI is right. Investigate rather than re-run.

If you have deployed the optional AWS `dev` path and want to run the suite against it — normally only to reproduce a failure specific to that environment — open the ingress rule per [§3.5](#35-connecting-to-aws-dev-optional-no-longer-required) and point `DATABASE_URL` at the `dev` endpoint (with `sslmode=require`). The fixture provisions its ephemeral database there exactly as it does locally.

### 6.1 Keep test infrastructure proportional

Write the smallest test that makes the production claim falsifiable. For database concurrency, that normally means arranging a genuine blocking operation, proving the original waiter resumes, and querying final committed state from an independent connection. It does not mean proving every possible failure of Python's multiprocessing or IPC implementation.

A helper deserves focused regression coverage when it could realistically:

- let a worker failure appear as a passing test;
- leave a PostgreSQL backend, transaction, advisory lock, or other persistent external resource that contaminates later tests; or
- cause repeatable CI hangs or instability in a supported environment.

Cover ordinary startup, success, assertion failure, timeout/cancellation, and teardown as applicable. Beyond those paths, require an observed incident or a concrete, realistic failure chain before adding fault injection. Assume standard-library cleanup primitives honor their documented contracts unless there is contrary evidence. Do not build and exhaustively test a second teardown framework solely to test the first.

When production assertions are reliable and CI isolation contains any residual test-process state, document theoretical limitations and proceed. See [delivery verification policy](#11-delivery-verification-and-phase-exit-review) for the blocking threshold and stop-loss rule.

Two rules that matter more here than in a typical project:

- **Every nontrivial constraint gets a positive *and* a negative test** (§32.1). The schema encodes domain invariants; an untested `CHECK` is an unverified rule.
- **Build test data through the same commands production uses** (§32.3). Inserting rows directly bypasses the subtype and state invariants that are the thing under test. Exception: a test whose subject *is* invalid data.

### 6.2 Running the suite against the code defaults, not your `.env`

A developer's `.env` may override settings that a few unit tests assert the *default* of; `tests/unit/test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production` fails when `DND_AI_LOCAL_SESSION_ALLOWED_ORIGINS` is set to anything but the default. A reviewer reproducing a full run should exercise the defaults without pinning the expected value (setting the variable to the default would make that test pass by construction). Two things are needed, because `tests/conftest.py` loads the repository `.env` into the process environment and `Settings()` also reads `.env` from the current directory:

1. remove the variable from the environment after conftest has loaded it, with a one-line pytest plugin kept **outside** the repository (so the test files and their per-test temporary dotenv handling stay as they are);
2. run pytest from a directory that contains no `.env`, naming the repository's config explicitly.

```python
# default_config_plugin.py  (any directory; put it on PYTHONPATH)
import os


def pytest_sessionstart(session):
    os.environ.pop("DND_AI_LOCAL_SESSION_ALLOWED_ORIGINS", None)
```

```bash
cd /path/to/an/empty/directory
PYTHONPATH=. python -m pytest -p default_config_plugin /path/to/dnd_ai/tests \
    --rootdir=/path/to/dnd_ai -c /path/to/dnd_ai/pyproject.toml -q -p no:cacheprovider
```

`DATABASE_URL` still comes from the repository `.env` through conftest, so the database tests run unchanged. Report a run made this way as "defaults, `.env` override removed", and a run made from the repository root with your `.env` as it is separately.

### 6.3 Running the CI shards locally (eight by default, as in CI)

```bash
uv run python scripts/run_sharded_tests.py
```

One command, Windows or POSIX. It reproduces CI's `postgres-tests` job: the same partition mechanism
(`CI_TEST_SHARD=<index>/<total>`, whole files dealt round-robin by `tests/conftest.py`), the whole of
`tests/` (unit, database and scenario). By default the suite is split into CI's eight partitions and all eight run
at once: eight simultaneous pytest workers, each with its own PostgreSQL cluster. `--shards N` changes both together,
N partitions run as N simultaneous workers and N clusters (`--shards 4`: four of each); there is no separate
concurrency setting. The cause of the "don't run shards
concurrently" warning above is that the migrations and downgrade tests create and drop
**cluster-global roles**, so two shards on one server collide. CI gives each shard its own server;
so does this script, with a throwaway PostgreSQL 18 cluster per shard (`initdb` into the run
directory, a free loopback port, `fsync` off because the data is disposable). It uses the PostgreSQL
18 binaries already installed (`PATH`, `C:\Program Files\PostgreSQL\18\bin`, `--pg-bin`, or
`DND_AI_PG_BIN`); your own server and databases are never touched, and nothing needs Docker.

What it does, in order:

1. **Checks its inputs.** Forwarded pytest arguments are an allowlist (`-x`, `-v`/`-q`, `--tb`,
   `--maxfail`, `--durations`, `-r...`). Anything that could change the database, directories,
   configuration, plugins or the set of tests is refused: `--basetemp` in either form, `-c`,
   `--rootdir`, `-p`, `-o`, `--confcutdir`, `--import-mode`, `-k`/`-m`, `--deselect`, `--ignore`,
   paths. Environment inputs that could do the same are removed from every child (`PYTEST_*`, libpq
   `PG*` other than `PGAPPNAME`, anything named `*DATABASE_URL*`, `PYTHONPATH` and similar); the run
   prints the names it dropped, never the values.
2. **Proves the partition.** It collects the whole suite and each shard's selection and fails (exit
   2) unless every test file is in exactly one shard with all of its tests, so a newly added test or
   file is covered by exactly one shard. The collections run at once, one process for the whole suite and one per
   shard (nine by default). `--verify-partition-only` stops here (about 20 seconds).
3. **Starts one server and one pytest process per shard, all at once** (eight of each by default, four of each
   with `--shards 4`), each with its own `DATABASE_URL`,
   `CI_TEST_SHARD`, `PGAPPNAME=dnd_ai_shard_<n>`, `TEMP`/`TMP`/`TMPDIR` and `--basetemp`. The
   configuration isolation of section 6.2 is built in, without pinning defaults: pytest runs from an
   empty directory, with the plugin that drops `DND_AI_LOCAL_SESSION_ALLOWED_ORIGINS`.
   `tests/conftest.py` still calls `load_dotenv()`, which would read the repository `.env` for anything
   the environment does not already hold (the application's own loader looks only in the current
   directory, which is empty). So `DND_AI_TEST_DATABASE_URL` is set to the empty string
   (python-dotenv never overrides a variable that is set); and after `.env` has loaded, the plugin
   removes every database URL input but `DATABASE_URL` (`DND_AI_DATABASE_URL`,
   `DND_AI_TEST_DATABASE_URL`, `MIGRATION_DATABASE_URL`, `API_DATABASE_URL` and any other name
   containing `DATABASE_URL`) and every `PG*` variable again, requires `DATABASE_URL` to be this
   shard's own URL, checks that the application's own resolved `settings.database_url` names the
   same cluster, and connects to check that the server's `data_directory` is this run's `pgdata`. A
   shard that fails any of these does not start its tests.
   Before `createdb` or any other write, each cluster is also proved to be this run's: the port must
   be free, the server must accept this run's password and report this run's `pgdata`, and its
   `postmaster.pid` must name the process the run started. `pg_isready` alone only says that
   something answers. A port that is taken, or answered by anything else, is abandoned for another
   port without a write; after three attempts the run stops.
4. **Reports** progress each minute, then per shard (exit status, counts, elapsed) and in total,
   including tests collected against tests executed (an all-green run must execute exactly what it
   collected). The exit status is nonzero if the partition check, any shard, or that comparison fails.

Everything a run creates is in `.tmp/shards/run-<stamp>-<pid>/` (gitignored): each shard's
`pytest.log` and `postgres.log` are always kept (the failure lines are repeated in the summary), and
the clusters, temp and basetemp directories are removed at the end (`--keep-data` keeps them). On
Ctrl+C the shards and servers are stopped and only that run's own directories are cleaned.

**Deadline reports.** When an HTTP race test's harness deadline expires (`tests/http_race_support.py`: a gate never
reached, a request that does not finish, sessions that never block), `tests/deadline_diagnostics.py` writes a report
**before** the assertion is raised and before any teardown, and the assertion message names the file. The runner points
each shard's `RUNNER_DEADLINE_DIAG_DIR` at `shard-<n>/deadline-diagnostics/`, which is kept with the logs (a run that
produced reports prints their count and directory). A report holds the requests' completion and exception state, every
thread's stack, the tasks of every open asyncio event loop the collector tracks (a loop that a caller froze with
`gc.freeze()` is not scanned; the report gives the number of frozen objects it skipped), the pool's checkout state,
every live gate and its listener, and *all* backends of the test database (idle and idle-in-transaction included, with
locks, blockers and the deadlock counter) read over a separate connection, plus machine context, and, first, the
process's long cyclic garbage collections. Requests, gates, checkouts, events and event loops are attributed to the
pytest session in which they appeared: anything an earlier (or enclosing) session left running is listed apart, never
as the current session's. Each section is read at its
own instant, so a request that resumes after the deadline can appear in a later section (the gate section says when it
was captured). The report never extends the deadline, retries, skips or masks the assertion, and a failing collector is
reported as failed while the others still run. `faulthandler_timeout = 600` additionally dumps all stacks of a test that
makes no progress at all. A past stall whose cause was not found is **not** a flake: if one recurs, read its report; if
it does not recur, its cause is still unresolved.

**The gate's arrival deadline and accumulated garbage.** A gate must be *reached* within `WAIT_SECONDS` (15 s) of
arming (`http_race_support.Arrival`). Reaching it is **published** by one atomic, non-blocking claim, the first thing
the request thread does, and its time is a clock reading taken *after* the claim, by the request thread or, if that
thread has not recorded one yet, by whoever next finds the claim. The first reading stored is the arrival time for good.
A gate is on time exactly when its recorded time is at or before the deadline, which proves the publication was too:
a publication after the deadline fails even if the request thread began marking before it, and one whose time was
recorded by the deadline passes however late the test thread observes it. The guarantee is one-sided: a claim made
before the deadline whose time is first recorded after it (the request thread stalled between claiming and storing its
reading, and a look past the deadline recorded its own) **fails**, conservatively, and every look agrees; that interval
has no wall-time bound. A pass is never wrong; a timely claim can still fail. Each look reads the clock before checking for a publication, so a
look that finds none once the deadline has passed means any later publication is late as well, and every look at one
deadline (a test thread whose wait timed out included) makes the same judgement. Nothing is signalled before the
claim, so an interruption before it leaves nothing and a retry starts over; after it, the publication stands and a
retry completes its notification. Waiters wake on a lock the publisher releases once and wait on it only up to their
own deadline, so a request thread that stalls, even inside a notification, never holds a test thread; when the test
thread can report is not bounded (a thread that cannot run reports late). Before the fixtures and body of
every test whose module uses the race harness (directly or through another test module), `tests/conftest.py` runs one
full garbage collection (`http_race_support.settle_before_race_test`). Long shard processes accumulate cyclic garbage
(the race tests build an application per call), and a collection of that debt inside a gate wait reproduced the E4
timeout (the P15-C11 investigation, sections 12.4 to 12.10 of the [C11 S01 plan](delivery/p15-c11-s01-assignment-storage-plan.md)).
Settling removes the accumulated debt before anything the test times or sets up (settling inside the test, on entering
a gate, moved a two-second role expiry relative to its race). It is a plain collection: it freezes nothing and keeps
the automatic-collection setting and the objects a caller froze, so the deadline report's task scan still covers
every event loop the collector tracks (only loops a caller froze are skipped, and counted). It costs time: a full
collection walks every long-lived object before each of about 2,500 race tests (with four shards a full run took 78
minutes instead of about 31; the eight-shard figures are in the plan's sections 12.8 and 12.10). The report's
class-level SQLAlchemy listeners and its collection callback are installed once per process, at `pytest_sessionstart`
(before collection and before any test runs a worker; importing the harness installs nothing, and a gate or request
refuses to register without them, so the harness is supported only under pytest), and never removed: adding or
removing a class-level listener mutates the collection a worker may be iterating mid-dispatch. Instead, each pytest
session is a recording session (`tests/conftest.py`: begun at `pytest_sessionstart`, ended at `pytest_unconfigure`,
whether the session passed, failed or was interrupted), an in-process `pytest.main()` nests its own inside, and ending
one leaves an enclosing session's recording and every listener in place. Attribution is by the session current when a
checkout or event happens; when a request an earlier session left running is still alive, the report says the
attribution is approximate, since its resumed work would be counted as the current session's. A detached connection
is dropped from the checkout list. Settling does not bound a collection the test itself
triggers, and no deadline is credited with collection time (a collection's callback interval can include time in
which other threads ran). The gate's hold, `Request.wait`, direct waits on `gate.reached` and the blocked-session
waits use wall time.

What a settle costs depends on the live heap. FastAPI 0.141.1 memoises each dependency callable's kind (generator,
async generator, coroutine) in three `lru_cache` functions of `fastapi.dependencies.models` whose keys hold the callable,
so a per-app override (a bound method or closure) kept its application, harness and test clients alive for the rest of the
process: about 4.7 M tracked objects and a 2.7 to 3.3 s settle after 250 tests of shard 2, against 0.6 M and about 0.3 s.
`tests/fastapi_cache_support.py` clears those caches after every test, in a `finally` around the last `pytest_runtest_teardown`
implementation (after the fixture finalizers, also when one fails, and before the next test's settle). It uses FastAPI-private names, so
`pytest_sessionstart` stops the run once, with the remedy, if an upgrade moves them. `tests/unit/test_fastapi_cache_support.py`
shows the retention and its removal through a real pytest run.

On Windows every shard's server and pytest process (eight of each by default, so sixteen processes; eight with
`--shards 4`) are put in a Job Object that kills them when the runner's handle closes. The coverage is partial, and
this is what it is:

- **In the job:** those servers and pytest processes and everything they create *after* they were assigned to it.
- **Outside the job:** the short-lived utilities the runner starts with `subprocess.run`:
  `postgres --version`, `initdb`, `pg_isready`, `createdb`, `pg_ctl stop`, `taskkill`, and the
  `pytest --collect-only` processes of the partition check. A hard kill of the runner while one is
  running leaves it to finish on its own.
- **The window:** between `Popen` returning and the assignment a child is already executing and may
  have started children of its own (a server its auxiliary processes, pytest a subprocess). Those
  are not in the job, because a job only captures processes created after the assignment. Python
  cannot close this window (it cannot create a process suspended).
- **What is handled:** each step (create, configure, assign, confirm membership) is checked; the run
  refuses to start if the job cannot be set up, and a process that cannot be assigned is killed and
  the run stops. On a normal exit and on Ctrl+C the runner kills the pytest process trees and stops
  the servers itself, with or without a job.

After a **hard kill** of the runner (Task Manager, `taskkill /F`) the job ends the servers and pytest processes
and whatever was created after their assignment, but nothing ran the runner's cleanup: that run's
`shard-*/pgdata`, `tmp` and `basetemp` directories remain under `.tmp/shards/run-<stamp>-<pid>/`, and
anything created inside the window or by an in-flight utility may still be running. Check for stray
`postgres.exe` and `python.exe` processes, then delete that run directory by hand. Nothing is written
anywhere else, and your own server is untouched.

Extra pytest arguments go after `--` (for example `-- -x`), subject to the allowlist above;
`--shards N` changes the count. The local default is CI's eight (`DEFAULT_SHARDS = CI_SHARDS`, set in `ci.yml`), so a
local run groups the suite exactly as CI does, and runs all eight partitions at once. On a smaller machine
`--shards 4` covers the same whole suite as four partitions run as four simultaneous workers (and four clusters):
both the grouping and the concurrency change, so a file can land in a different shard than in CI.

A second cause of one run harming another was fixed alongside: every pytest session used to delete
every other session's `.tmp/pytest-tmp-*` directory at startup, so a focused test run started while a
full run was in progress removed the full run's temporary files. A run now holds an exclusive lock on
`<its directory>.lock` for as long as it lives, and the sweep skips any directory whose lock is held
(`tests/unit/test_pytest_tmp_setup.py`). Creating that lock file and sweeping both happen under one
short mutex file (`.tmp/sweep.mutex`), so a sweep can never see a lock file that its owner has created
but not yet locked; a two-process test holds a registrant in exactly that interval. The runner's own directories are outside that pattern.

**Resource constraints.** Eight servers and eight test processes (the default) have completed full runs on 16 logical
CPUs and 31 GB of RAM; peak memory was not recorded, and four of each were comfortable on the same machine. A smaller
machine runs the same shards slower, and a few timing-sensitive tests
(the lock-wait observations and the worker start-up handshake timeouts) are the first to fail under
CPU starvation. Judge such a failure by rerunning its file alone, and report both results.

**Local full backend verification**, when called for, is this runner (all of `tests/`) plus the checks that are not pytest:
`uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy src`, `uv lock --check`,
`uv run alembic -c database/alembic.ini check` (the migrations job) and `git diff --check`. The
portal and the Foundry module have their own npm commands (section 7). Focused runs are unchanged:
`uv run pytest tests/unit` needs no database, and `uv run pytest path/to/test_file.py` runs against
the server `DATABASE_URL` names, as before.

### 6.4 Testing authorization and lock order (R01)

A write route is protected by a final authorization check as the last statement before COMMIT ([ACCESS_CONTROL, "Authorization timing and the final check"](api/ACCESS_CONTROL.md#authorization-timing-and-the-final-check-r01-s6)). Tests for such a route and for the locks around it follow these rules; they are what slice reviews have asked for.

- **Route inventory.** Every write route inside the R01 bound is finalized, pending or an explicit planned exclusion, exactly once. `uv run python -m tests.r01_manifest` (from the repository root) regenerates `tests/r01_route_manifest.json` and `src/dnd_ai/api/r01_pending_routes.py`; the unit pins in `tests/unit/test_r01_pending_routes.py`, `test_r01_route_manifest.py` and the per-slice `test_r01_*_route_shape.py` files fail until the counts and family sets are moved deliberately in the same change. The production pending set can be empty: tests of the pending-plan mechanism use a **test-only** pending route (a monkeypatched registry entry), never a production route.
- **Real route, real guard.** Drive the route through its HTTP entry point on a pool engine with the commit guard installed (`tests/database/test_r01_s5e2_lock_order.py`'s `Pool`, `client_for` and `NthGate`). A refusal test parks the request at its final statement (`^WITH clock AS MATERIALIZED \(SELECT clock_timestamp\(\) AS t_auth\)`), commits the change from outside, releases, and asserts the refusal code, that **every durable write rolled back**, that nothing is disclosed in the body, that nothing is left open (idle-in-transaction, checked-out connections, advisory locks), and that a retry after the change is undone succeeds. A `Recorder` pins that exactly one final statement runs and that only the COMMIT follows it. A gate fires once (`NthGate` stops the n-th match); a later request that matches the same pattern passes through.
- **Observe a lock claim before documenting it.** State a wait or an order in a doc only after a test shows it with `pg_blocking_pids` (the waiting backend, the holder, the statement), in both arrivals for races. A role revoke, role expiry or membership end cannot COMMIT while a request holds the campaign row `KEY SHARE`, so a lapse of that kind is committed **before** the request's first campaign-referencing write or the one-way wait is tested directly; changes that take no such lock (a role-capability removal, an account deactivation, a plain lifecycle `UPDATE`) can be committed at the final statement. `assert_clean` flags every driver exception, including an expected unique violation behind a 409; use a narrower assertion where that is the intended outcome, and always assert the deadlock counter did not move.
- **Fail-before and mutations.** Run the new tests against `git archive <parent> src` placed first on `PYTHONPATH` and report which fail and which pass (the passing ones must be controls). Mutate the production source one change at a time (a removed final check, a dropped requirement, a weakened binding), require each to be killed, include a no-op control that must survive, and verify the source is restored byte-identical (compare `sha256` before and after).
- **Isolation for verification runs.** Use a disposable PostgreSQL 18 cluster (`initdb` into a scratch directory, loopback only). Start it with an explicit port and address (`pg_ctl start -o "-p <port> -c listen_addresses=127.0.0.1"`): without them it tries the default port, which is a developer's own server. Override all three of `DATABASE_URL`, `MIGRATION_DATABASE_URL` and `API_DATABASE_URL`, set `DND_AI_TEST_DATABASE_URL` empty, run from an empty working directory with absolute paths (see §6.2), and never touch the developer's server or `.env`.
- **Reporting.** A failed run stays recorded as failed; its rerun is reported separately and does not replace it. Say whether a failure was in a test, in the environment or in the source, and say what was **not** run (for example the shard runner of §6.3). Focused passes and a full shard run are different evidence.

---

## 7. Code quality

```bash
uv run ruff format .
uv run ruff check . --fix
uv run mypy src
```

Run all three before committing, subject to the [Phase 15 verification policy](#113-phase-15-verification) for the affected change. CI runs them without `--fix`.

Portal changes have their own checks because `portal/` is an independent npm
project:

```bash
cd portal
npm test
npm run lint
npm run build
```

Run all three before committing portal work, subject to the [Phase 15 verification policy](#113-phase-15-verification) for local test scope. The build command includes the
TypeScript project build (`tsc -b`) as well as the Vite production build.

`scripts/verify.sh` wraps the read-only form of these checks, plus the
pytest layers and `alembic check`, as a single command that prints one
PASS/FAIL line per stage instead of each tool's full output — `full` output
is only shown for a stage that actually fails:

```bash
scripts/verify.sh quality   # ruff format --check, ruff check, mypy src — no database
scripts/verify.sh full      # quality + tests/unit + tests/database + tests/scenario + alembic check
```

See the script's header comment for every mode, including the opt-in,
explicitly destructive `migration-round-trip` stage — cheap and safe against
your own local server, and the reason the downgrade round trip is now expected
every phase rather than only at close ([§4](#4-database-and-migrations)).

The script's `dev`-ingress handling applies only when `DATABASE_URL` points at
the optional AWS `dev` endpoint. Against a local/self-hosted server —
including `compose.yaml` — there is nothing to open or revoke.

---

## 8. Continuous integration

CI is the project's merge gate, not advisory, per [ADR 0012](adr/0012-self-hosted-docker-deployment-and-ci-verification.md) — it verifies the same self-hosted PostgreSQL 18 target the project deploys, not AWS RDS.

`.github/workflows/ci.yml` defines seven job families, none of which need AWS credentials or repository secrets:

**`lint-and-type-check`**: `ruff format --check`, `ruff check`, `mypy src`.

**`foundry-module-check`** (Phase 11 workstream 7): `actions/setup-node`, then `node --test` (portable automatic discovery) and `node packaging/package.mjs` inside `foundry-module/` — one of the two client jobs using Node; independent of every other job, needs no PostgreSQL or Docker.

**`portal-check`**: `npm ci` from the committed `portal/package-lock.json`, then
`npm test`, `npm run lint`, and `npm run build` inside `portal/` (Node 24). It is
independent of every other job — no PostgreSQL, Docker, Python, or Foundry — so the
Python and Foundry jobs are not verification of the React application; this one is.
Run the same three commands locally before pushing portal changes.

**`postgres-verification`** — a `postgres:18.4` GitHub Actions service container, health-checked before the job's steps run — covers, per [PLAN.md Phase 1 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#phase-1-database-bootstrap), [§24.0 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#240-verification-policy), and [DATABASE_CONVENTIONS.md §25.6](DATABASE_CONVENTIONS.md#256-migration-testing):

- migration from an **empty** database through all revisions to head
- migration state confirmation (`alembic current --verbose`)
- a full downgrade-to-base/upgrade-to-head round trip
- seed idempotency — apply the complete seed set twice and require byte-identical lookup rows
- schema comparison — autogenerate against head must produce an empty diff, proving migrations and metadata agree

**`postgres-tests`** runs the full pytest suite (`tests/unit`, `tests/database`, `tests/scenario`) as eight parallel matrix shards (four took 28-31 minutes for the slowest, and one was cancelled at the 30-minute cap), each against its own fresh `postgres:18.4` service container — `tests/conftest.py` provisions its own ephemeral database off it exactly as it does against a local server. The suite outgrew a single 30-minute job (PR #66: ~26 minutes of pytest alone). `CI_TEST_SHARD=<index>/<total>` makes `tests/conftest.py` keep only that shard's test files (whole files, dealt round-robin in sorted order — disjoint and together covering every file, proven by `tests/unit/test_conftest_sharding.py`); unset, as locally, every test runs. To reproduce one CI shard locally, run `CI_TEST_SHARD=2/8 uv run pytest`. Don't run several shards concurrently against one local server: migrations and downgrade tests create and drop cluster-global roles (`migration_owner` and the application roles), and concurrent sessions collide on them (`tuple concurrently deleted`) — CI avoids this by giving every shard its own server. Locally, [`scripts/run_sharded_tests.py`](../scripts/run_sharded_tests.py) does the same ([section 6.3](#63-running-the-ci-shards-locally-eight-by-default-as-in-ci)).

**`docker-build`**: validates `compose.yaml`/`compose.ci.yaml`, builds the application image, brings up disposable PostgreSQL via compose, and runs the `migrate` service against it as an end-to-end smoke test of the self-hosted deployment topology itself.

**`persistence-check`**: proves `compose.yaml`'s named PostgreSQL volume survives `--force-recreate` (a marker row written before recreation is still there after), then that `down -v` actually removes it — against the production volume mechanism itself, not `compose.ci.yaml`'s disposable tmpfs override.

Seed idempotency became a required CI step in Phase 2 when the first lookup content was added. Every later seed change participates in the same check; use `apply_seed()` for consumed YAML files. Some Alembic revisions insert fixed reference codes inline. Keep authored campaign content in application commands and respect the frozen seed manifest.

A pull request that changes schema without green `postgres-verification` and `postgres-tests` jobs (every shard) should not merge. Local results do not substitute for it — CI runs on a clean, disposable environment every time, which a long-lived local server does not guarantee ([delivery verification policy](#11-delivery-verification-and-phase-exit-review)).

AWS RDS is no longer part of CI. Anyone who deploys the optional Terraform under `terraform/` is responsible for verifying that path themselves — see [ADR 0012](adr/0012-self-hosted-docker-deployment-and-ci-verification.md) for what that trades away.

`scripts/wait_for_ci.py` polls a pushed commit's GitHub Actions run to
completion and reports only pass/fail, fetching per-job/per-step detail only
when the run actually failed:

```bash
uv run python scripts/wait_for_ci.py   # current HEAD's most recent run
```

---

## 9. Writing application code

Layer placement is the thing reviewers check first. From [SYSTEM_ARCHITECTURE.md §5](architecture/SYSTEM_ARCHITECTURE.md#5-layering):

- `api/` — authentication, authorization, input validation, routing, response shaping. **No domain rules.** Error responses and logs are non-disclosing by construction, not by convention: `dnd_ai.api.errors._API_ERROR_CONTRACTS` maps each *exact* recognized `ApiError` subclass (`UnauthorizedError`/`ForbiddenError`/`NotFoundError`/`ConflictError`) to its one fixed `(status_code, error_code, safe_message)` triple — an unrecognized subclass, or any mismatch between an exception's current attributes and its registered triple (a status paired with the wrong code, an altered message), falls back to the identical fixed internal-error contract; `dnd_ai.api.errors._SUPPORTED_HTTP_EXCEPTION_STATUSES` is the equally explicit, closed set of framework HTTP statuses this application forwards to a response (currently just FastAPI/Starlette's own routing 404 and 405) — any other status, however HTTP-shaped, gets the same fixed internal-error fallback rather than being forwarded verbatim; an unrecognized/missing database integrity SQLSTATE is an internal error (500), not a guessed 400/409; a generic unique/exclusion conflict (409) never promises retrying will help — only a command's own exception type may say that, for a demonstrated optimistic-concurrency/idempotency case; a generic request-validation response never carries a field *location* at all, and never a pydantic `type` string either — only a small, fixed public vocabulary (`missing`/`invalid_type`/`invalid_format`/`out_of_range`/`invalid`) this module owns, mapped by exact dict lookup, capped in count, with every unmapped or custom pydantic type — including an identifier-shaped one a `PydanticCustomError` could produce — falling back to `invalid`; validation failures are logged through the same sanitized, fixed-shape path every other handler uses, and every handler computes exactly one validated `(status, code, message)` triple reused for both the response and the log line; and an accepted client `X-Correlation-Id` must be a canonical UUID — anything else is replaced with a freshly generated one rather than trusted, echoed, or logged.
- `commands/` implements business mutations. Request-scoped commands use the caller’s transaction. See [transaction boundaries](architecture/SYSTEM_ARCHITECTURE.md#7-transaction-boundary) for multi-transaction workflows.
- `queries/` — reads only. Never mutates.
- `domain/` — invariants, allowed transitions, event construction, knowledge visibility. See [the domain layer](architecture/SYSTEM_ARCHITECTURE.md#54-domain-layer) for SQL-backed decisions.
- `persistence/` holds table metadata and seed machinery. Queries and database functions resolve effective state.

Recurring requirements when writing a command:

- One PostgreSQL transaction per world change ([§7](architecture/SYSTEM_ARCHITECTURE.md#7-transaction-boundary)). External calls to AI providers, Discord, or Foundry go **after** commit, never inside the transaction.
- A state change needs a causal event, and both commit atomically (rule 6 in [CLAUDE.md](../CLAUDE.md#5-non-negotiable-architectural-rules)).
- Entity creation, mutation, archival, and deletion follow the specific command in [ENTITY_LIFECYCLE.md](ENTITY_LIFECYCLE.md) — including its required transaction steps.
- Support idempotency keys on externally-triggered commands (§26.4).

---

## 10. Definition of done

Before opening a pull request:

- [ ] The work matches the current phase in [roadmap](delivery/roadmap.md), or the deviation is stated explicitly
- [ ] Schema changes follow [DATABASE_CONVENTIONS.md](DATABASE_CONVENTIONS.md), checked against the anti-patterns in §34
- [ ] New tables and important columns carry comments (§31)
- [ ] Migration runs up **and** down cleanly against a fresh database on your local/self-hosted PostgreSQL 18 server (§3, §4)
- [ ] Your local/self-hosted server is PostgreSQL 18.x, matching what CI runs — a mismatch invalidates the local result ([DATABASE_CONVENTIONS.md §2.1](DATABASE_CONVENTIONS.md#21-supported-postgresql-version))
- [ ] Constraints have positive and negative tests
- [ ] Tests target production behavior or a credible regression; any new test-harness fault injection satisfies [delivery verification policy](#11-delivery-verification-and-phase-exit-review)
- [ ] Code sits in the layer [SYSTEM_ARCHITECTURE.md §5](architecture/SYSTEM_ARCHITECTURE.md#5-layering) prescribes
- [ ] Appropriate local checks pass: code changes use `ruff format --check`, `ruff check`, `mypy src`, and affected/full suites as required; documentation-only changes use §11.2
- [ ] CI is green on the pushed commit — containerized PostgreSQL 18 verification ([§8](#8-continuous-integration), [delivery verification policy](#11-delivery-verification-and-phase-exit-review)). A green local run is not a substitute; a red CI run after a green local one is a real defect or local/CI drift, not flakiness to re-run away
- [ ] If the change adds or alters a deployable, it runs via `compose.yaml` and was exercised there; an AWS deployable additionally needs the (optional, no longer required) AWS verification described in [PLAN.md §31.8 (historical)](https://github.com/NemesisGhost/dnd_ai/blob/53416d5/docs/PLAN.md#318-per-phase-deployment-expectations)
- [ ] No secret, credential, or connection string is committed
- [ ] Any new cross-cutting concept is reflected in the relevant `docs/` file **in the same change** — these documents are meant to stay current, not be reconciled later
- [ ] If this change completes a phase, the phase exit review in [delivery verification policy](#11-delivery-verification-and-phase-exit-review) is done: verification/acceptance record written with SHA, method, results and CI run, recurring obligations re-checked, next phase reviewed and amended
- [ ] Phase closure is not blocked solely by theoretical failures of test-only cleanup primitives; lower-risk limitations are documented and delivery continues

## 11. Delivery verification and phase exit review

Development uses local/self-hosted PostgreSQL 18; CI repeats verification against disposable
containerized PostgreSQL 18. AWS is optional and is not the current CI merge gate. Local
and CI versions, extensions and bootstrap roles must agree. Investigate a red CI result;
a passing retry without an explanation does not establish a cause.

A phase closes only after its specified acceptance criteria, local migration/test evidence,
final-head CI, and any required deployed/Compose/manual exercise are recorded. Store the
SHA, environment, exact check, observed result, CI run ID and limitations in its active
verification/acceptance record. Completed records can later be retired to immutable Git
history with a concise DELIVERY_HISTORY entry. This changes document storage, not the
evidence required for closure. Distinguish local, CI, browser, scripted, AT and owner evidence.

Re-check object ownership by `migration_owner`, default privileges as the runtime roles,
seed idempotency, positive/negative constraints, comments, FK indexes, and supported
downgrade/upgrade behavior on disposable databases. Never run a downgrade-to-base on the
working database. Review the next phase's first-time mechanisms, due deferrals and
falsifiable exit criteria; update the roadmap/topic contract in the same change.

Before requiring additional harness work, record the credible production/CI failure,
realistic trigger, why containment is insufficient, smallest correction/test, and cost
relative to deliverables. Once production invariants, realistic scenarios, ordinary cleanup
and final-head CI pass, record theoretical helper limitations as nonblocking and continue.
Reopen only for concrete production risk, false results, persistent external-state leaks
or repeatable CI instability. The current ISSUE_GRADING_RUBRIC governs disposition.

### 11.1 Coverage targets

Database coverage includes subtype consistency, same-world constraints, time ordering,
branch inheritance, state uniqueness, event/state atomicity, quest transitions and visibility.
Application tests cover authentication, role/grant/revocation, non-disclosure, idempotency,
rollback and filtering before AI context assembly. Cross-domain scenarios use DUNGEON_FLOW.

Property-based targets: timeline resolution, relationship participant combinations,
event-effect application, quest dependency graphs, world-time ordering. Performance targets:
effective-state queries, NPC context, dungeon maps, session ingestion, knowledge filters,
branch resolution. These are strategy requirements, not claims of completed coverage.

Browser boundary coverage should exercise activation/login/session/logout/reset, uniform
failed-auth/recovery behavior, no durable browser-readable credentials, CSRF rejection,
context changes, GM/player/observer boundaries, grant/session/device revocation, two-device
Foundry isolation, feature-disabled surfaces making no requests, and hidden-resource
non-disclosure. Keep it proportional; jsdom tests do not prove real-browser or AT behavior.

### 11.2 Documentation-only changes

For prose, links and comment-only reference updates, inspect the diff, validate changed
local links/anchors and run `git diff --check`. Do not create a database or run the full
application suite solely for a documentation reorganization. If a tool/test reads a changed
document or a comment edit changes behavior, run the affected check and report it separately.

### 11.3 Phase 15 verification

**Owner-approved amendment, 2026-12-01.** For the remainder of Phase 15, this section supersedes conflicting verification instructions, including C11 §12.2's former local full-suite gate. It changes the evidence required going forward. Every earlier run retains its recorded result and limitations.

| Stage or change | Required evidence |
|---|---|
| Implementation | Run the affected tests and directly relevant security and compatibility checks. Use mutation probes where they materially demonstrate that a test detects a security or behavioral regression. Choose probes for the distinction they establish. |
| Independent review | Inspect the change and run targeted checks. Broaden the review runs only for a concrete concern and identify it. |
| Checkpoint PR | Obtain complete passing CI on the final PR head for full-suite verification. Record the head, run and results. Check the workflow against the checkpoint requirements, identify checks CI omits, and cover those separately. If the PR head changes, verify CI on the new head. |
| Documentation only | Carry forward executable-code evidence at its original revision. Run the documentation checker, changed link/table checks and `git diff --check`, plus any automatically triggered CI. |
| Test-only correction | Run the affected test files and checks for the helpers they exercise or change. Checkpoint CI supplies broad coverage. |

**Delivery boundaries (owner direction, 2026-12-10).** They apply to every checkpoint planned or continued from this date. Earlier plans, reviews and their findings keep their original scope.

| Level | Owns | Meaning |
|---|---|---|
| Checkpoint | Planning and the PR | One plan covers all of the checkpoint's admitted slices; there is no separate planning gate per slice. One PR per checkpoint, opened only after every included slice is independently reviewed; no slice-only PR |
| Slice | Independent review | One independent review per completed slice, over its whole commit range. A CHANGES REQUIRED verdict leads to correction commits and a re-review of the correction |
| Task | A commit | Each task is one implementation commit, made in the planned order without a review gate between tasks. A records commit after the slice's last task marks the slice ready for review |

Stop between tasks only for a genuine blocker or an applicable repository requirement. The "Independent review" row above is the slice review; the "Checkpoint PR" row is the single checkpoint PR.

A duplicate local full-suite run is optional. Launch one only after explaining the specific risk that warrants it. Small corrections and documentation edits do not automatically trigger local full suites.

Allow one recorded rerun for an apparent intermittent failure. If it repeats, perform targeted triage. Record failures, incomplete runs, isolated passes and reruns separately, with their scope and revision. Preserve production assertions and report every failure. Quarantining a test requires an explicit disposition. Reducing coverage also requires owner approval unless the owner has already authorized that reduction.

Track test-performance work separately unless it prevents usable required verification. Browser and accessibility checks, actual zoom, pilots, human verification and owner acceptance each retain their existing tier, timing and evidence requirements.

## 12. Contribution and assistance

Use a feature branch and explain what changed and why. Review the diff and staged paths
before committing, especially in a shared checkout. Commit examples, source, migrations,
lockfiles and documentation; never credentials, local `.env`, Terraform state, tfvars or
generated build output. Document new cross-cutting behavior in its topic authority.

The implemented OpenAI-compatible provider uses Chat Completions; provider configuration
and secrets are described in `.env.example`. Discord integration remains roadmap work.
Keep secrets in private local environment/host-mounted configuration and out of Git.
For portal setup use [portal/README](../portal/README.md); optional AWS setup is in
[INFRASTRUCTURE](operations/optional-aws.md). The [documentation index](README.md) routes design
questions. Report reproducible issues with sanitized expected/actual behavior at the
repository issue tracker; never include tokens, passwords or authenticated headers.
