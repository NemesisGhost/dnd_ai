# Character authoring manifest

> **Withdrawn (2026-12-03).** The owner decided that all pre-release data is disposable ([ADR 0021 amendment A-1](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#49-amendment-a-1-disposable-pre-release-data-owner-decision-2026-12-03)). No restored-copy run, dispositions file, access diff or character-manifest acceptance is required. This guide, the CLI and the loader are removed in [P15-C13-S02-T01](../delivery/p15-c13-s02-fresh-authoring-plan.md#41-t01-fresh-schema-and-tooling-removal-behavior-neutral). Do not run it. The text below is kept until that removal.

This guide runs the read-only per-character authoring manifest and its effective-access diff for the [character-manifest](../delivery/work-register.md#character-manifest) gate. The manifest feeds the owner's per-character decisions about player-character authoring ([ADR 0021 §4.5](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#45-migration), OD-19). It changes nothing: nothing is applied, no delegation is granted, and authorization is unchanged. ADR 0020 decision 6 governs until the P15-C13-S02 cutover. Plan: [P15-C13-S01 §5](../delivery/p15-c13-s01-authoring-responsibility-plan.md#5-t02-per-character-manifest-and-reproducible-effective-access-diff).

## 1. Prepare an isolated restored copy

Run the manifest only against an owner-provisioned **restored copy**, never the live database. Nothing in this guide connects to the owner's deployment.

**Before starting, the owner must provide or approve each item** in [plan §7.5](../delivery/p15-c13-s01-authoring-responsibility-plan.md#75-restored-copy-manifest-handoff):
- the dump;
- the environment;
- the upgrade of the copy;
- who runs it;
- the output location and retention.

1. **Fix the code.** Use a clean checkout of the commit that will run the manifest, and record its full SHA. Then run `uv run alembic -c database/alembic.ini heads`. It reads only the migration scripts, and its head is the revision the copy must reach (`153_authoring_responsibility` or later). Never use `uv run --python …` in the main checkout.
2. **The owner's dump.** The owner makes a custom-format dump of the authoritative database ([Database recovery: backup](DATABASE_RECOVERY.md#backup)) and hands over the file. Record:
   - the dump date;
   - the file's SHA-256 (`sha256sum`, or `Get-FileHash` in PowerShell);
   - the source revision, as the owner reports it.
3. **An isolated project.** Follow the [isolated restore drill](DATABASE_RECOVERY.md#isolated-restore-drill) exactly: a unique project name, a disposable env file with a fresh password, and the `migrate` image built from the step-1 checkout.

   The manifest CLI runs on the host (the image excludes `scripts/`), so add a scratch override file **outside the repository** that publishes `db` on loopback only:

   ```yaml
   services:
     db:
       ports:
         - "127.0.0.1:<unused port>:5432"
   ```

   - Pass both files to every command: `-f compose.yaml -f <scratch>/manifest-port.yaml` for Compose, and two `--compose-file` flags for `database_recovery.py`.
   - Add `--allow-published-db-port` to `preflight` and `restore`.
   - The acknowledged binding must print as `127.0.0.1`, never all interfaces.
   - Run `restore --mode fresh` with the owner's dump.
4. **Upgrade the copy to head.** Run `docker compose --env-file <disposable env> -p <project> -f compose.yaml -f <override> --profile tools run --rm migrate`. Its `MIGRATION_DATABASE_URL` comes from the disposable env file, so it reaches only the copy. Record the revision before and after. The tool refuses any revision but the code's head.
5. **Verify the copy.** Run `database_recovery.py verify` against the project with the same files. Include at least:
   - `--check "SELECT count(*) FROM character.characters" "<count>"`. Take the count from the owner if they recorded it on the source, otherwise record the copy's count as observed.
   - One `--check … "0"` for each of `character.character_authoring_delegations`, `character.character_authoring_legacy_exceptions` and `character.character_authoring_origins`.
   - `--check "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() AND backend_type = 'client backend' AND pid <> pg_backend_pid()" "0"`, so no application or worker is connected.
6. **Maintenance.** Run `ANALYZE` on the copy once, through `docker compose … exec db psql -U postgres -d dnd_ai -c "ANALYZE"`, and let it finish. This is standard post-restore maintenance. Earlier intermittent drift refusals were suspected to involve background analyze, but that cause was not established; see the [review record](../delivery/p15-c13-s01-authoring-responsibility-plan.md#104-independent-review-of-t02-and-combined-s01-codex-2026-12-02).

If any step fails, stop and keep the project for inspection, as the drill guide says. Do not tear it down automatically.

## 2. Run the manifest

```text
DND_AI_DATABASE_URL=postgresql+psycopg://postgres:<disposable password>@127.0.0.1:<port>/dnd_ai \
PGOPTIONS='-c default_transaction_read_only=on' \
  uv run python scripts/character_authoring_manifest.py manifest --output <outside the repository>/manifest.json
```

- **Target.** Set the URL explicitly in the same command. Confirm it names the copy's loopback port and the disposable password, never a deployment's `.env`. `PGOPTIONS` makes every session on that connection read-only at the server, in addition to the tool's own check.
- **Run it twice.** Two runs on the quiet copy must report the same content digest. Rerun step 5's verify counts afterwards to confirm the copy is unchanged.

- **Read-only.** The tool reads one `READ COMMITTED, READ ONLY` transaction. The production access resolvers require read committed, so a repeatable-read snapshot cannot use them. Before and after each build, it compares PostgreSQL's `pg_current_snapshot()` visibility representation (`xmin:xmax:xip`). A transaction gets a top-level transaction ID on its first write. A source-row writer that commits during the multi-statement build changes transaction visibility; that body is discarded. A writer already active at both checks remains invisible to each READ COMMITTED statement until it commits. Equality of the two representations is a bounded visibility check, not proof that no transaction began or ended: read-only transactions need not acquire an ID. Unrelated transaction-ID activity can also conservatively trigger retries or refusal. The tool retries up to three times without waiting, then refuses if every attempt sees a changed representation. If that happens, stop whatever is writing to the copy and run it again.
- **Output stays out of Git.** Every output path must lie outside the repository's working tree; the tool refuses one inside it. The files contain character, campaign and user names and IDs from the copy. They contain no email, credential or token.
- **Exit status.** `0` on success. `2` when the run is refused, with every problem listed.

The manifest lists every character on every world:

- its markers;
- the evidence: relationships, ADR 0021 §2.10 controller candidates, control assignments, sessions, encounters, events, state timelines with their campaigns and ruleset pins, campaign profiles, grants, builds, portrayal versions, audit, and `player_user_id`;
- its **prior access** to each operation, computed by the production resolvers;
- whether S02 would write a `pending` exception for it (every player character);
- its ambiguity flags.

Archived campaigns are listed as latent principals, with their lifecycle. `future_campaigns_on_world` stands for campaigns not yet created.

## 3. What the owner adjudicates

The owner writes a dispositions file. It has one entry per character, and names the digest of the manifest it adjudicates:

```json
{
  "manifest_digest": "sha256:…",
  "dispositions": [
    {"character_id": "…", "disposition": "replace", "campaign_ids": ["…"],
     "operations": ["identity_edit", "lifecycle_submit"], "reason": "…"}
  ]
}
```

- **`keep`** keeps the legacy exception.
- **`replace`** keeps stewardship plus delegations of the named operations to the named campaigns.
- **`steward_only`** keeps stewardship alone. It is a proposal: how it is stored is OD-C13-3.

A character without an entry stays `pending`, and its access does not change. Evidence never decides a disposition.

The tool refuses the whole file, listing every problem, for any of these:

- an NPC or unknown character;
- a campaign on another world;
- an unknown operation;
- a missing or empty reason;
- a duplicate entry;
- any world-wide, bulk or wildcard form;
- a stale manifest digest;
- any entry that would add a principal.

## 4. Run the diff

```text
uv run python scripts/character_authoring_manifest.py diff --manifest <manifest.json> \
  --dispositions <dispositions.json> --output <outside the repository>/diff.json
```

The diff reads no database. For each character it shows the principals the post-cutover rule would remove for each action: campaigns, `future_campaigns_on_world` and users. It prints a text summary.

The operation-to-action mapping is **provisional until OD-C13-2 is decided**, and the diff says so. Without `--dispositions`, every character stays `pending` and the diff is empty.

**Order:**
1. **Baseline diff.** Run the diff first without `--dispositions`. It must report 0 characters with differences. If it reports any, stop: the all-`pending` guarantee failed.
2. **Owner's diff.** Run it with the owner's file. A refused file is corrected by the owner, never by the operator.
3. **After OD-C13-2.** Once the mapping is decided and the code carries it, rerun only the diff. The manifest does not depend on the mapping.

## 5. What the gate record keeps

The [character-manifest](../delivery/work-register.md#character-manifest) record keeps:

- the restored copy's identity:
  - dump date and file SHA-256;
  - source revision, and the copy's revision before and after the upgrade;
  - the code commit that ran the tool;
- the manifest, baseline-diff, dispositions and diff content digests (`content_digest`, which excludes the generation time and tool version), and the mapping status the diff names;
- per-character dispositions, with their reasons and the affected principals;
- the ambiguous characters left `pending`;
- the intended differences.

It keeps digests and counts, not the files' content. The per-character detail stays in the owner-retained files that those digests identify. After the S02 apply, it lives in PostgreSQL (plan OD-C13-4).

## 6. Retain and tear down

- Keep the output files where the owner approved, outside the repository, until the owner accepts or rejects the record. Then delete or archive them as the owner directs.
- Keep the copy until acceptance if the owner wants reruns. Then remove it deliberately with the drill guide's `teardown --confirm-teardown`, and delete the disposable env file and the scratch override.
- A rerun after any change to the copy produces a new manifest digest. A dispositions file naming the old digest is then refused.
