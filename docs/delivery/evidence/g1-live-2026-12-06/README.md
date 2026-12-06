# C17 g1-live recovery verification — 2026-12-06

**Disposition: INCOMPLETE.** The isolated backup/restore, campaign-local character-core checks, and exercised post-restore operations passed. The complete §8.4 acceptance matrix did not: the A-player caller, encounter-preparation HP, and shared-location cases were not exercised. This evidence does not satisfy g1-live and does not authorize G1 activation. OD-C17-2 remains open.

## Merge and runtime provenance

- Actual PR #87 merge: `96968be38e761616e885deb400f1432c801b6c72`; parents are base `f803e0a450cf948c8b3bc70d269a7adfb04b456e` and reviewed head `10875a26836bb31ba9c42119a6b9f793d1f91438`.
- Tested synthetic merge `32c1eaa2c17d4348238226bc4103beae1ec01477` has the same tree as the actual merge.
- Exact-head PR CI run `47609470145` and main push CI run `47655869414` succeeded.
- The branch was fast-forwarded and pushed to the actual merge commit; no rewrite occurred.
- Both API images were built from merged checkout, SHA `96968be38e761616e885deb400f1432c801b6c72`. Source image ID: `sha256:7ee10d553fc76e353391316238cea0a85a66d38e50d43013e54af9e5e85319e9`. Restored API image ID: `sha256:0b865f16802c36a77ae878a6b4c4971330ea78bbe11dc5d4660a2c7126ab751d`. `/healthz` returned `ok` on both. The application exposes no served-SHA endpoint; provenance is the merged checkout used as Docker build context.

## Isolation and recovery

Disposable source project: `c17g1src7fa1ecdb85`, API loopback port 18129. Fresh restore project: `c17g1dst7fa1ecdb85`, API loopback port 18130. Each had generated credentials, its own Docker network and volume. PostgreSQL 18.4 ran in both; database ports were unpublished. Neither the owner stack nor the existing `dnd_ai` project on port 5433 was used.

Schema revision in both: `161_character_core_cutover`. Source cluster identifier: `7716192043549274155`. Restored cluster identifier: `7716194554893668395`.

Supported backup command:

```powershell
uv run python scripts/operations/database_recovery.py backup --project c17g1src7fa1ecdb85 --env-file .env.c17g1src7fa1ecdb85 --compose-file compose.yaml --db-user postgres --db-name dnd_ai --output .tmp/g1-backup.dump
```

Backup SHA-256: `F9CAF9A2D3F0A83C222B8071FF17E7206152EB7D1841FE546C142211DBC21A01`.

The supported `restore` command used the destination project and env file, `compose.yaml`, this dump, `--db-user postgres --db-name dnd_ai --mode fresh --confirm-drop --confirm-restore`. `database_recovery.py verify` returned `OVERALL: PASS`; checks included repository head 161, revision-161 trigger present and enabled, exactly two campaign character-state rows, and one legacy row at HP 77/80. The legacy contents were unchanged after restore.

## Pre-backup and restored visibility matrix

API reads were captured for GM access in A, B and C before backup and repeated on the restored API. Successful responses compared byte-for-byte. For B/C encounter lookup, both responses were 404 with the same safe code/message; only request-specific correlation IDs differed. The summary matrix is in [visibility-matrix.json](visibility-matrix.json).

The full sanitized response pairs (all fields retained except request correlation IDs) are in [api-matrix-responses.json](api-matrix-responses.json). The file records the HTTP status, before/after bodies, and equality result for each read.

| Campaign | Character view HP | Sheet/builds | Encounter lookup |
|---|---|---|---|
| A | 15/20 | `A Campaign Build` active | Encounter detail includes the HP-changing damage turn |
| B | 12/12 | `Shared Two` world-shared build active in B | A's encounter is 404 |
| C before post-restore initialization | HP null/uninitialized | No active build; sheet build ID/label null | A's encounter is 404 |

C's character view and sheet show shared identity K, while state remains uninitialized. The legacy row exists as a retained historical-shaped row; no reader returned its 77/80 values. B's attempt to correct A's event returned the same non-disclosing 404 as an inaccessible event. C's pre-initialization HP write returned 409 `character_state_not_initialized`.

## Post-restore operations and attribution

- A's new HP write returned 200; exact same-key/same-payload replay returned a byte-identical response and created no second operation.
- A's authorized void/correction returned 200 and restored HP 14 to 15 under OD-C17-1 option (a).
- The new HP effect was attributed to campaign A, carried transaction ID `5172` and destination system identifier `7716194554893668395`; `pg_xact_status` was `committed`.
- The correcting HP effect was attributed to A, carried transaction ID `5174` and the same destination system identifier; `pg_xact_status` was `committed`.
- Campaign C initialized after restore (201) and independently changed HP (200).
- B's post-restore correction request against A's event returned 404. A/B state and the relevant correction count were identical before and after.
- As `app_read_write`, a legacy INSERT and a protected HP UPDATE both failed in revision 161's trigger with SQLSTATE `55000`.

## Failures and corrected attempts

1. Scratch Compose override creation initially failed due to PowerShell expression syntax; correction happened before containers started, and both configurations then rendered.
2. The first source migration connection failed because `migration_runner` had not yet been created. No migration ran. The source was migrated through the cluster bootstrap `postgres` connection and reached 161.
3. `Invoke-WebRequest` did not send the secure `__Host-` session cookie on HTTP. Repeating requests with the cookie explicitly supplied by `curl` worked; `/auth/session` returned 200.
4. A's build activation was refused while K was draft, and then while A's clock was unset. The supported API publish workflow and calendar/time/clock setup corrected those preconditions.
5. A retry of B's already successful activation with a stale expected build was refused; it is not counted as a pass.
6. The first world-time request lacked a calendar/date and was validation-refused. The corrected supported calendar/date request succeeded.
7. `pg_xact_status(created_transaction_id::xid)` failed as an inspection query because the column type is `xid8`; `pg_xact_status(created_transaction_id)` confirmed committed stamps.

No production defect was demonstrated. These setup and query failures remain separate from corrected evidence.

## Verification limits and cleanup

The A-player caller was not exercised. No session was created, so encounter-preparation HP was not captured; encounter detail is not a substitute. Shared identity in B/C was observed, but no shared location was created or checked. Therefore this drill is **not a g1-live PASS**. Complete those cases in a subsequent separately recorded run before activation. OD-C17-2 remains open; no development database access, reset, deployment, operational activation or actor-s acceptance occurred.

After the evidence was pushed, the supported teardown tool removed only `c17g1src7fa1ecdb85` and `c17g1dst7fa1ecdb85`, including containers, networks and volumes. Generated env files, overrides, password files and dump were removed. The unrelated `dnd_ai` project and `.g4-live-ids.json` were preserved.
