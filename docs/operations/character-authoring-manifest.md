# Character authoring manifest

This guide runs the read-only per-character authoring manifest and its effective-access diff for the [character-manifest](../delivery/work-register.md#character-manifest) gate. The manifest feeds the owner's per-character decisions about player-character authoring ([ADR 0021 §4.5](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md#45-migration), OD-19). It changes nothing: nothing is applied, no delegation is granted, and authorization is unchanged. ADR 0020 decision 6 governs until the P15-C13-S02 cutover. Plan: [P15-C13-S01 §5](../delivery/p15-c13-s01-authoring-responsibility-plan.md#5-t02-per-character-manifest-and-reproducible-effective-access-diff).

## 1. Restore a copy

Run the manifest only against an owner-provisioned **restored copy**, never the live database. Restore a recent dump into an isolated cluster ([Database recovery](DATABASE_RECOVERY.md#isolated-restore-drill)), with no application or worker connected to it.

The copy must be at the code's migration head. The tool refuses any other revision. Record the dump date and the revision.

After the restore, run `ANALYZE` on the copy once and let it finish as standard post-restore maintenance. Earlier intermittent drift refusals were suspected to involve background analyze, but that cause was not established; see the [review record](../delivery/p15-c13-s01-authoring-responsibility-plan.md#104-independent-review-of-t02-and-combined-s01-codex-2026-12-02).

## 2. Run the manifest

```text
DND_AI_DATABASE_URL=<restored copy> \
  uv run python scripts/character_authoring_manifest.py manifest --output <outside the repository>/manifest.json
```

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

## 5. What the gate record keeps

The [character-manifest](../delivery/work-register.md#character-manifest) record keeps:

- the restored copy's identity: dump date and revision;
- the manifest, dispositions and diff content digests (`content_digest`, which excludes the generation time and tool version);
- per-character dispositions, with their reasons and the affected principals;
- the ambiguous characters left `pending`;
- the intended differences.

It keeps digests and counts, not the files' content.
