# C16 g4-live recovery verification (2026-12-05)

**Verdict: PASS.** This is the synthetic recovery exercise required by [C16 plan §8.3](../../p15-c16-origin-aware-event-visibility-plan.md#83-g4-live-operational-evidence-separate-from-the-pr). All disposable project data was synthetic. No development database or owner Compose project was accessed or modified.

## Code and isolated resources

- Merged runtime source SHA: `f803e0a450cf948c8b3bc70d269a7adfb04b456e`.
- Requested branch baseline during the drill: `7c338989ea311ca282b7444c84fdd9a8a6827e97` (equal to origin). `src/` and `database/` are unchanged between these SHAs. The restored API image was built from the requested baseline.
- Source Compose project: `g4live-api-20261205084630-47cedd3c`, API at `127.0.0.1:18117`, database unpublished, volume `g4live-api-20261205084630-47cedd3c_dnd_ai_pgdata`.
- Fresh restore project: `g4live-restore-20261205-c74c2d91`, API at `127.0.0.1:18118`, database unpublished, volume `g4live-restore-20261205-c74c2d91_dnd_ai_pgdata`.
- Both database containers ran PostgreSQL 18.4. The first empty setup project was `g4live-20261205084049-d6357afb`, API port 18116; it was not used for the matrix.
- Source and restored schema revision: `160_effect_authoring_rule`.
- Source system identifier: `7715831400815063083`. Restored cluster system identifier: `7715843263112433707`.

The database owner is `postgres`; the event-effect table owner is `migration_owner`. The retained-shape fixture INSERT ran under `SET ROLE migration_owner`; a superuser set `session_replication_role=replica` for that one INSERT and restored `origin` in the same transaction. The resulting historical-shaped row has NULL transaction and cluster stamps.

## Recovery commands and checks

The supported `scripts/operations/database_recovery.py` tool created the custom-format backup and restored it into a fresh, separately credentialed Compose cluster. The backup SHA-256 is:

`3F3257D833B2AD6A3430EFC190DAFD7871F24970DBCE122A078865613CB5BF55`

Commands (credential values are held only in ignored per-project env files):

```powershell
uv run python scripts/operations/database_recovery.py backup --project g4live-api-20261205084630-47cedd3c --env-file .env.g4-live-api --compose-file compose.yaml --db-user postgres --db-name dnd_ai --output $env:TEMP\g4live-20261205-source.dump
uv run python scripts/operations/database_recovery.py restore --project g4live-restore-20261205-c74c2d91 --env-file .env.g4-live-destination --compose-file compose.yaml --db-user postgres --db-name dnd_ai --dump-file $env:TEMP\g4live-20261205-source.dump --mode fresh --confirm-drop --confirm-restore
uv run python scripts/operations/database_recovery.py set-role-password --project g4live-restore-20261205-c74c2d91 --env-file .env.g4-live-destination --compose-file compose.yaml --role app_read_write --password-env-var G4_DEST_APP_READ_WRITE_PASSWORD
uv run python scripts/operations/database_recovery.py verify --project g4live-restore-20261205-c74c2d91 --env-file .env.g4-live-destination --compose-file compose.yaml --db-user postgres --db-name dnd_ai --check "SELECT count(*) FROM campaign.effect_component_classes" 35 --check "SELECT count(*) FROM campaign.effect_component_classes r JOIN campaign.effect_classes c USING(effect_class_id) WHERE c.code='campaign_mechanical'" 8 --check "SELECT count(*) FROM campaign.effect_component_classes r JOIN campaign.effect_classes c USING(effect_class_id) WHERE c.code='shared_narrative'" 17 --check "SELECT count(*) FROM campaign.effect_component_classes r JOIN campaign.effect_classes c USING(effect_class_id) WHERE c.code='shared_knowledge'" 10 --check "SELECT count(*) FROM campaign.event_effect_attributions" 6 --check "SELECT count(*) FROM pg_constraint WHERE conrelid='narrative.event_effects'::regclass AND conname='fk_event_effects_target_component' AND NOT convalidated" 1 --check "SELECT count(*) FROM pg_trigger WHERE tgrelid='narrative.event_effects'::regclass AND tgname='tr_event_effects_require_origin_attribution' AND tgdeferrable AND tginitdeferred AND NOT tgisinternal" 1
docker compose --env-file .env.g4-live-destination -p g4live-restore-20261205-c74c2d91 -f compose.yaml build migrate
docker compose --env-file .env.g4-live-destination -p g4live-restore-20261205-c74c2d91 -f compose.yaml -f $env:TEMP\g4live-restore-20261205-c74c2d91.compose.yaml build api
docker compose --env-file .env.g4-live-destination -p g4live-restore-20261205-c74c2d91 -f compose.yaml -f $env:TEMP\g4live-restore-20261205-c74c2d91.compose.yaml up -d --wait api
```

Restore preflight passed: the destination `db` published no host port, the archive was readable, the migration image was present, and its migration URL targeted the named destination. Restore completed. A new destination-only `app_read_write` password was set with `set-role-password`; database dumps do not include cluster role passwords. The tool's remaining missing-password warnings concern unused login roles, not the API's `app_read_write` role.

`database_recovery.py verify` returned **OVERALL: PASS**. Its default checks confirmed roles/ownership, extensions, 245 domain tables and revision 160. The added read-only checks all passed:

| Check | Expected | Actual |
|---|---:|---:|
| Effect registry rows | 35 | 35 |
| `campaign_mechanical` registry rows | 8 | 8 |
| `shared_narrative` registry rows | 17 | 17 |
| `shared_knowledge` registry rows | 10 | 10 |
| Attributions restored | 6 | 6 |
| Registry FK exists and is `NOT VALID` | 1 | 1 |
| A5 authoring trigger exists, deferrable and initially deferred | 1 | 1 |

## Synthetic visibility matrix

Campaigns A and B share a timeline. Campaign A has attributed HP, condition, item-award and party-knowledge effects. The item award is mixed: A's GM sees `inventory_entries.location`, `item_ownership`, and `item_state`; B's GM sees only `item_ownership`. Narrative events in A and B were created through the supported session create/start/log API sequence. A retained-shape HP effect was inserted without attribution or transaction/cluster stamp.

The full sanitized API snapshots include event search IDs, category counts, summaries, world event details and links, GM effect components, and correction-preview outcomes:

- [Before backup](visibility-before-backup.json)
- [After fresh restore](visibility-after-restore.json)

Before backup and after restore, the same results were observed: A GM sees 7 events, B GM sees 4, and A player sees 7. B's view includes the shared narrative events and mixed item award, but excludes A's HP, condition, and knowledge-only events. B sees only the mixed award's `item_ownership` effect. The retained event is absent from search/counts; A and B GM reads and correction previews return 404. A player's world detail returns 404, while GM-only read/correction routes return 403. Visible event lists, counts, event/link fields, filtered components, and correction answers compare exactly. Only request-specific `correlation_id`, `csrf_token`, and `browser_session_id` fields were excluded from comparison; all other response fields are preserved and deep-equal.

## Post-restore write, identity boundary and correction

The supported HP endpoint created event `f51107ad-f733-4a4e-9934-5ae1844c655f` in A (17→15 HP). Its `current_hit_points` effect had committed transaction ID `5229`, cluster identifier `7715843263112433707`, and an A attribution. `pg_xact_status` returned `committed`. This new destination stamp differs from the source-cluster identifier, while restored historical effects retain their original source stamps and the retained-shape effect remains unstamped.

A's correction preview returned `can_correct: true`; its correction request returned 200 and restored HP to 17. The compensating effect was attributed to A and stamped with the destination cluster identity. B's correction attempt against the A event returned 404. Database state immediately before and after B's unauthorized request was identical: original status `recorded`, zero correction rows, one original effect, HP 15, and last event ID equal to the attempted event. The authorized correction then changed the original status to `corrected`, added its correction row, and restored HP.

Detailed sanitized request receipts are in [the authorized correction record](authorized-post-restore-correction.json), [the refused unauthorized attempt](unauthorized-correction-attempt.json), and [the attributed destination write](attributed-post-restore-write.json).

## Failures and corrections retained

1. The original generic `session_narrative` request from the earlier drill was not retained in a script or log; its exact payload, response body and correlation ID cannot be recovered. This is explicitly separate from the reproduction below.
2. A new reproduction used `POST /campaigns/{A}/events` with `event_type_code=session_narrative`, valid `world_time_id`, name/details and synthetic cause fields, but no session. It returned HTTP 400 with `validation_failed` and the generic message `The request could not be processed.` The complete request and response, including correlation ID, are in [the reproduction receipt](refused-session-narrative-reproduction.json). This is an invalid drill setup: the API's supported narrative-log flow requires creating and starting a campaign session, then writing through `/sessions/{session_id}/log`. No production defect was demonstrated. The drill was corrected using that documented API flow for both A and B.
3. The first reproduction used HTTPS against the plain HTTP port 18117 and failed TLS before reaching the API. It was corrected to HTTP while retaining the configured HTTPS Origin. The next attempt returned 401 because the secure `__Host-` cookie was not sent by the HTTP client; manually supplying the cookie header reached the API and produced the 400 above.
4. An early matrix capture returned 404 for B GM reads. The account session was confirmed with `/auth/session`; a clean capture then returned 200 for B summary, search and counts. The early output did not retain response bodies, so its cause is undetermined and it is not used as recovery evidence.
5. An optional attempt to add a second GM role to the synthetic B campaign owner returned HTTP 409 `conflict`; no row changed. The owner role already provided the required authorized B reads, so the extra assignment was unnecessary and abandoned.
6. Read-only metadata queries initially used the wrong attribution schema/table name and a malformed `pg_control_system()` composite-field expression. Those queries failed without changing data and were corrected to `campaign.event_effect_attributions` and `(pg_control_system()).system_identifier`.
7. A temporary matrix output path was initially wrong and overwrote a scratch matrix artifact. The final before/after snapshots were recaptured to their distinct filenames above and compared equal. No credentials or original `.g4-live-ids.json` were overwritten or committed.

The earlier 57 event-visibility/effect tests and 11 transaction-identity tests were reused without rerunning. This recovery result adds live backup/restore and post-restore API/identity evidence; it does not replace those records or erase any failure above.

## Cleanup and scope

After this evidence was committed and pushed, the supported teardown tool removed the three named `g4live-*` drill projects and their containers, networks and volumes. Generated per-project env files, overrides, dump, scratch files and project-tagged API/migrate images were removed. Post-cleanup inspection found no g4live project, container, volume or image. The unrelated `dnd_ai` project remained healthy on port 5433 with its existing volume. `.g4-live-ids.json` was inspected: it contains synthetic IDs and API receipts, no credentials; it was preserved locally and excluded from the commit.

G1/C17, G2/C18 and G3/C19 were not started or activated. No development database reset, deployment, PR merge or owner acceptance occurred.
