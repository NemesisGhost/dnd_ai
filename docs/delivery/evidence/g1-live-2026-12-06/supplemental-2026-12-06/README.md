# C17 g1-live supplemental completion - 2026-12-06

**Disposition: SUPPLEMENTAL ACCEPTANCE PASS. Combined g1-live: PASS, with the verification limits below.** This is a separate completion attempt linked to [the original §10.18 drill](../README.md). The original drill remains recorded as **INCOMPLETE** and its stated limits are preserved; this record completes its three omitted acceptance checks. It does not authorize operational G1 activation. OD-C17-2 remains open.

## Provenance and isolation

- Starting `phase15/completion` HEAD and origin both matched `6b5ff97423077afb2d3f43ce91b055186d219b76`; the worktree had only the pre-existing untracked `.g4-live-ids.json`, which was preserved. No concurrent agent or writer was active.
- The merged implementation SHA is `96968be38e761616e885deb400f1432c801b6c72`. The review checkout is a descendant of that merge, and `git diff --quiet 96968be38e761616e885deb400f1432c801b6c72 HEAD -- src database scripts tests` confirmed all implementation-bearing paths match the merge tree. Source and destination API images were built from that code-equivalent checkout. The API has no served-SHA endpoint; provenance is established by the build context, not an API claim.
- The source project was `g1suppsrcaa9be6eb` on loopback API port 19281; the fresh restore project was `g1suppdstaa9be6eb` on port 19282. Both used isolated Compose networks and fresh named volumes, generated credentials, and unpublished PostgreSQL ports. The unrelated `dnd_ai` owner project on port 5433 was not used. No development database was accessed.
- Source and restored databases reported schema revision `161_character_core_cutover`. Supported verification returned `OVERALL: PASS`; added read-only checks confirmed the expected HP row, open location-history row, and revision. Both APIs returned `/healthz` `ok` after startup.

## Supplemental source and acceptance results

Through the source API, a synthetic A-player account accepted a campaign A invitation and received an owner relationship to character K. K's campaign A state was initialized at 17/24 HP. A session and pending encounter were prepared with K as a participant. A settlement was authored and published in the shared world, then the supported travel endpoint moved K to it in A. Campaign B shares A's timeline.

The expected and actual source/restored results are in [matrix.json](matrix.json), including HTTP statuses, selected response values, SHA-256 hashes, and comparison outcomes. Successful API bodies were byte-identical before backup and after restore. For expected 403 refusals, status, safe code and message matched; request-specific correlation IDs were excluded.

| Check | Expected and observed before backup | After restore | Result |
|---|---|---|---|
| A-player character view | 200; HP 17/24; location is the shared settlement | Same response bytes | Pass |
| A-player character sheet | 200; no active build in this synthetic fixture | Same response bytes | Pass |
| A-player builds list | 403 `forbidden`; the player lacks `canon.edit`, so build state is not disclosed | Same status/code/message | Pass; expected authorization refusal |
| A-GM encounter preparation | 200; K is shown at 17/24 HP | Same response bytes | Pass |
| A-player encounter-preparation query | 403 `forbidden`; preparation is a GM authoring surface | Same status/code/message | Pass; expected authorization refusal |
| Shared location read in A and B | Both 200; same location ID, name and canon/lifecycle state | A and B bodies remain equal and match their source bodies | Pass |
| Character location after travel | Travel in A returns 200 and moves K; A and B views expose the same `current_location_id`. B's HP remains uninitialized (`null/null`). | Both campaign views byte-identical to source | Pass |

The shared-location result covers behavior, not only identity visibility: an actual A-campaign travel changed K's current location, and B observed the same timeline-scoped location while its campaign HP stayed uninitialized.

## Backup and fresh restore

The supported backup command completed after travel:

```powershell
uv run python scripts/operations/database_recovery.py backup --project g1suppsrcaa9be6eb --env-file .env.g1suppsrcaa9be6eb --compose-file compose.yaml --compose-file .tmp/g1supp-aa9be6eb/src-compose.yaml --db-user postgres --db-name dnd_ai --output .tmp/g1supp-aa9be6eb/supplement.dump --overwrite
```

Backup SHA-256: `428ABB14B2F9245B0E063C3B9C397F2AFB3D3A82017F8F3A7D8CAF434CC06D40`.

The supported fresh restore command was:

```powershell
uv run python scripts/operations/database_recovery.py restore --project g1suppdstaa9be6eb --env-file .env.g1suppdstaa9be6eb --compose-file compose.yaml --compose-file .tmp/g1supp-aa9be6eb/dst-compose.yaml --db-user postgres --db-name dnd_ai --dump-file .tmp/g1supp-aa9be6eb/supplement.dump --mode fresh --confirm-drop --confirm-restore
```

The final read-only verification command was:

```powershell
uv run python scripts/operations/database_recovery.py verify --project g1suppdstaa9be6eb --env-file .env.g1suppdstaa9be6eb --compose-file compose.yaml --compose-file .tmp/g1supp-aa9be6eb/dst-compose.yaml --db-user postgres --db-name dnd_ai --check "SELECT version_num FROM core.alembic_version" "161_character_core_cutover" --check "SELECT count(*) FROM campaign.campaign_character_state WHERE campaign_id='7dabc08a-77ff-4bc1-993c-e23ee63ed6ee' AND character_id='f2e8e1b7-8b24-463f-850e-04913e642069' AND current_hit_points=17 AND maximum_hit_points=24" "1" --check "SELECT count(*) FROM campaign.character_location_history WHERE character_id='f2e8e1b7-8b24-463f-850e-04913e642069' AND location_id='149cc17e-030a-4c22-84f4-b20f7ae12001' AND departed_at_world_time_id IS NULL" "1"
```

`verify` returned `OVERALL: PASS`. The destination API was started with the isolated Compose files after restore. Its application-role password was set from the generated destination URL using `database_recovery.py set-role-password --role app_read_write --password-file`; password values are excluded. The destination API then served the same checks from the restored database.

An earlier supplemental archive (`E7E41341BC8D0E84EF8FC5625CEA35F6A6A748B4083396460ABB1BE6FB03F6B9`) was restored before the actual travel check was added. It is not the final acceptance archive; the backup and fresh restore were repeated after the move, and only the final checksum above anchors the final matrix.

## Setup failures and corrections

- Reusing the ruleset ID from the earlier drill caused a synthetic world-creation refusal because a fresh migration seeded a different ruleset UUID. The available current canon ID was read from the isolated source database, then the world was created successfully. The failed request created no world.
- The first campaign request followed that failed world creation and had a null timeline; it was refused and created no campaign. The corrected campaign requests used the successful primary timeline.
- A session request without its required title was validation-refused; the corrected request created the session.
- Encounter preparation was initially refused with `clock_required`. A supported calendar, world-time and clock sequence established campaign time, after which preparation succeeded.
- On the first destination API start, a source role password had been applied while the destination URL held a separately generated password. Startup failed authentication. The destination role was reset using the password extracted locally from its generated environment file; the API then became healthy. No application data was written by the failed start.
- The first archive/restore preceded the travel refinement and was superseded as described above. Its results are not conflated with the final run.

No production defect was demonstrated. These setup refusals and corrected attempts remain separate from the passing acceptance results.

## Combined disposition and limits

The earlier §10.18 drill supplies the campaign-local character-core, legacy-write block, correction/replay, attribution and post-restore operation evidence. This supplemental run supplies only the missing A-player read, encounter-preparation HP, and actual shared-location behavior through the same merged implementation tree and schema revision. Taken together, the planned §8.4 acceptance criteria are met; therefore combined g1-live is **PASS**. The original §10.18 **INCOMPLETE** verdict remains historical evidence and is not overwritten.

This supplemental run intentionally does not repeat the original full matrix or broad suites. Its conclusion depends on the §10.18 evidence for those other cases. It uses synthetic disposable data only. No development-database access, development reset, deployment, operational activation or actor-s acceptance occurred. OD-C17-2 remains an owner decision. G1 activation still requires the separate §8.5 approval and activation record.

After the sanitized evidence was pushed, the supported teardown removed only `g1suppsrcaa9be6eb` and `g1suppdstaa9be6eb`, including containers, networks and volumes. The four named API/migrate images, the two generated env files and `.tmp/g1supp-aa9be6eb` were removed. The unrelated `dnd_ai` owner project remains running. `.g4-live-ids.json` remains unchanged at SHA-256 `5C5E6B53C7CD45D0EEC528412E0B2B2198F1D121ABE595588B43714C2069C6C2`.
