# D/P15-C11-S01 implementation plan: store and resolve control assignments

Owner register rows: [P15-C11](work-register.md#p15-c11), [P15-C11-S01](work-register.md#p15-c11-s01), [P15-C11-S01-T01](work-register.md#p15-c11-s01-t01), [P15-C11-S01-T02](work-register.md#p15-c11-s01-t02). Governing contract: [ADR 0021](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) §2.1–§2.6, §2.9–§2.10 (owner-accepted, [adr21](work-register.md#adr21)); decisions OD-2 and OD-14; tests T2, T3, T5 (resolution part) and T25 (index replacement, clock boundaries, no branch inheritance) in [rules foundations §8](rules-foundations.md). The companion slice is [S02](p15-c11-s02-control-changes-plan.md). Checkpoint coordination for both slices is in [section 12](#12-c11-checkpoint-coordination).

Prepared by Opus, 2026-11-25. **Planned; not implemented.** Amended by Opus, 2026-11-26, after T01 stopped on its R01 declaration stop condition. The amendment authorizes the R01 relationship-declaration correction in section 3.1 item 9 and changes sections 2.1, 3.1, 4, 6, 7, 10 and 11. The stop and its evidence are recorded in section 11.3. Amended again by Opus, 2026-11-26, after T02 stopped on the R01 authority-reader classes. That amendment selects the always-on campaign clock with an accurate reader constant and a reviewed clock class (section 3.2 item 3a; R-13 to R-16). It changes sections 2.1, 3.2, 4, 6, 7, 8, 10, 11 and 12. Amended a third time by Opus, 2026-11-26, after the T02 draft stopped on A5a's controller-vocabulary guard. That amendment narrows the guard to the matrix declaration (section 3.2 item 1a; R-17; E37; M20–M25) and changes sections 3.2, 4, 6, 7, 10, 11 and 12.

- Starting SHA: `dabd7d1ab92a1575eb3769e539074ccbab34de8e`, the reviewed C10 PR head, with a clean worktree.
- Plan-entry head: `ebe6c7241a581cff1e2fac265a3af9230c656fa1`, the C10 merge (PR #79), reached by fast-forward. Its tree equals `dabd7d1`'s; no history was rewritten.
- C10 merge bookkeeping is a separate documentation commit, `b0d314210d3dc216a8cdfa3ba57727f79485cb7a`, before this plan.
- The S01-T01 baseline is the commit that adds this plan (reported in the handoff). T02's baseline is T01's records commit, `34215f242ac3f2b110b541d4a5e78718bc80da91`; the T02 amendment commit follows it.
- CI: no run exists for C11.

## 1. Entry readiness and scope

**Checkpoint entry.** C11's prerequisites are [adr21](work-register.md#adr21) approved contract (owner accepted 2ca4648, 2026-11-06) and [r01](work-register.md#r01) owner accepted (f21fb23). Both hold. S01 has no slice-specific gate. S02's prerequisite, "S01 independently reviewed", is a real prerequisite, not a scheduling preference (section 12.1).

**Scope.** This is the storage and resolution half of P03-B control (register criteria: "Preserve legacy relationship rights. Both controllers receive the accepted bounded rights. Exclude assignment rows from the legacy resolver before exposing a writer.").

- **T01:** the assignment columns, derived and denormalized values, invariants and the replaced and new unique indexes on `security.membership_character_relationships`, with retained-data migration tests.
- **T02:** the closed `CONTROL_ASSIGNMENT_CAPABILITIES` matrix, an in-effect rule driven by the effective campaign clock inside the single authority statement, and every production reader of the table made to exclude assignment rows from the legacy path or to treat them by the assignment rule.

**Outside S01 and C11.**
- Writers: assign, replace and revoke are S02-T01; the OD-4a delegation is S02-T02. No route, command or seed in S01 creates an assignment row; only tests do.
- Player-profile reading and editing through control: [P15-C12](work-register.md#p15-c12) and [profile-authority](work-register.md#profile-authority).
- Controller operations, `lock_controller_operation_scope` and named intents: [P15-C20](work-register.md#p15-c20), after [g4-live](work-register.md#g4-live).
- Legacy-row retirement and the P03-C manifest: [P15-C13](work-register.md#p15-c13) and [character-manifest](work-register.md#character-manifest).
- Portal and other consumers: they use B's accepted scope ([actor-b](work-register.md#actor-b)).

## 2. Current behavior (at `ebe6c72`)

### 2.1 Source facts

| Concern | Today (source) |
|---|---|
| Table | `security.membership_character_relationships` (`persistence/tables/security.py:515`; migration `080_security_identity_and_access.py:~830-1018`). No `is_control_assignment`, `campaign_id`, `is_primary`, `assignment_period_kind`, `revoked_by_membership_id` or `revocation_reason` column. Alembic head `149_reservation_fk_deferrable`. |
| Scope trigger | `security.enforce_membership_character_relationship_scope()` (080:906), `BEFORE INSERT OR UPDATE` (080:1016): same-world character and timeline, same-campaign `granted_by_membership_id`, and `effective_period := NULL` when no start, else `[from, to)` over world-time `sort_key`s. |
| Uniqueness | `ux_membership_character_relationships_active_type` on `(campaign_membership_id, character_id, character_relationship_type_id) WHERE revoked_at IS NULL` (080:898). Nothing limits primaries per campaign. R01 plans name this index in `UniqueWait` declarations (`access_grant_plans.py:340,355`; `membership_end_plans.py:469`). |
| R01 declarations on the table (added 2026-11-26) | Five `WriteStep`s write the table: `GRANT_RELATIONSHIP_INSERT`, `CHANGE_RELATIONSHIP_INSERT`, `CHANGE_RELATIONSHIP_REVOKE_OLD` and `REVOKE_RELATIONSHIP` (`access_grant_plans.py:361-436`), and `END_REVOKE_RELATIONSHIP` (`membership_end_plans.py:460`). All five pin `RELATIONSHIP_TRIGGERS` (`membership_end_plans.py:304`, the scope function by `md5(prosrc)`). Two checkers apply to them. **Core**, at import (`domain/authorization_steps.py:1213-1223`): an INSERT names a `UniqueWait` for every named unique index of its table, and an UPDATE for each index whose key columns it sets. **Live catalogue** (`tests/r01_pre_write_catalogue.py`): it counts index dependencies through `pg_depend`, so predicate columns count too (lines 377-401). An omitted `NOT NULL` column must have a default (342-356), and the pinned triggers must equal the catalogue's for the command (427-438). The two live tests are `test_the_declarations_hold_against_the_live_catalogue` in `test_r01_s5e4_access_grants.py:974` and `test_r01_s5e3_end_membership.py`. No other R01 declaration writes the table. |
| Legacy resolver | `rels` CTE in `_ACCESS_CTES` (`domain/access.py:~1105-1135`): unrevoked, unexpired, `effective_to_world_time_id IS NULL`, timeline unset or the campaign's, type active, character active and canon. `_access_context_from_row` (`access.py:1626`) keeps a row's capability only if `BUILTIN_RELATIONSHIP_CAPABILITIES` (`access.py:169`) permits it. The whole decision is one statement (`read_authority_snapshot`, `access.py:1513`). |
| R01 reader tables (added 2026-11-26, T02 stop; at `34215f2`) | `AUTHORITY_READER_TABLES` (`access.py:1436`) must equal the tables the base statement plus the world and reveal sources name. `tests/unit/test_r01_authorization_structure.py:99` pins that, and line 113 checks that no route of the four post-write families (`authoring_scope`, `operation_scope`, `reveal_authority`, `route_capability_only`; 156 routes) writes a reader table outside `REVIEWED_POST_WRITE_TABLES` (`access.py:1470`: `core.entities`, `campaign.sessions` and the two revelation tables). The opt-in perspective tables (`campaign.timelines`, `campaign.timeline_clocks`, `core.world_times`, `campaign.campaign_parties`, `campaign.party_memberships`) are outside the constant today. They are read only with `with_perspective`, and only by the E2 engine routes, which are not in those families. Post-write writers of the clock tables, from the manifest and `src`: `POST /campaigns/{campaign_id}/clock/advance` and `…/clock/correct` (`campaign.timeline_clocks`) and `POST /campaigns/{campaign_id}/world-times` (`core.world_times`). All three are `operation_scope` routes with the single dependency campaign `canon.edit`. No post-write route writes `campaign.timelines`; its writers are the world timeline routes (`no_campaign_capability`). Each of the three registers exactly `route.canon.edit` and `campaign.canon.edit` (`api/access.py:168`, `commands/_content.py:53`; pinned for two of them by `test_r01_s4_operation_routes.py:567`). Both predicates call `has_capability` with no target, which reads `role_capabilities` only (`access.py:378`). |
| In-statement clock | `_PERSPECTIVE_CTES` (`access.py:1363`) already resolves the effective clock in SQL exactly as `queries/campaign_clock.resolve_effective_clock` does (own clock row, else the parent's bounded at the branch point, recursively). It is opt-in (`with_perspective`). |
| Capability consumers | `has_capability(..., character_id=)` adds `character_capabilities[character_id]` to the baseline (`access.py:~420`). `api/world_explorer.py:116` discovers characters from `set(access.character_capabilities)`. `queries/bootstrap.py:377` offers a perspective only for `character.view_knowledge`. No route checks `character.control`, `character.edit_mechanical_state`, `character.view_player_profile` or `character.edit_player_profile`; the last two codes do not exist. |
| Other readers of the table | `api/parties.py:176` (D4-C party roster: legacy `owner`/`primary_controller`/`co_controller`; its comment and [shared-characters §10.13](shared-characters.md) say an in-effect assignment qualifies after P03-B); `queries/access_overview.py:350` (Sharing panel member relationships, with change and revoke actions in the portal); `queries/effective_access.py:152` (explanations; "the panel must not show a source the resolver would not honour"); `queries/content_preconditions.py:186` (archive block, open-end rule); `queries/audit_history.py:372` (joins by relationship command names); `commands/access_grants.py:752,901` and `commands/access_grant_plans.py:1022,1238` (legacy change and revoke, by row id); `commands/memberships.py:1387` and `membership_end_plans.py` (membership end revokes every unrevoked row of the membership); `commands/entity_lifecycle.py:241` (physical-delete blocking). |
| Archive serialization | `archive_entity` locks the entity `FOR UPDATE` before `archive_blocked_reason` (`entity_lifecycle.py:~795-810`). |

### 2.2 Plan-entry reproduction results

A temporary database test (`tests/database/test_c11_repro_tmp.py`, run once against the local PostgreSQL 18 server at `ebe6c72`, then deleted; 5 passed) logged:

| ID | Finding | Kind |
|---|---|---|
| R1 | Two live `primary_controller` rows for two memberships on the same character in one campaign both insert (`live primaries in one campaign: 2`). | **Demonstrated gap** against ADR 0021 §2.3 (at most one live primary per campaign and character). Legacy rows keep this behavior; the new index applies to assignment rows only. |
| R2 | A legacy `primary_controller` row confers `discover`, `view_summary`, `view_full`, `view_inventory`, `view_knowledge` and `view_private`, and not `character.control`. | **Guard** (legacy rights preserved). |
| R3 | A legacy row with a start world time after any clock, on a campaign with no clock, still confers its capabilities (open-end rule, no clock). | **Guard** (ADR §2.4 item 6: legacy semantics unchanged). |
| R4 | The access overview lists a live legacy primary row; `archive_blocked_reason` returns no block when the only unrevoked row has a closed period. | **Guard** for the overview; the archive result is the baseline that T02 changes for dated assignment rows. |
| R5 | None of the six assignment columns and no `character.assign_control` capability exist. | Baseline fact. |

Source-inspected only (not reproduced): an undated assignment-shaped row would be indistinguishable from a legacy row to every reader in section 2.1 and would confer `view_private` and `view_knowledge`; membership end revokes every unrevoked row of the membership regardless of type; archive and an assignment writer would serialize on the entity row.

## 3. Changes

### 3.1 T01: storage, invariants and uniqueness

Migration `150_control_assignments` (revalidate the next free revision at start), additive, one transaction:

1. **Columns** (ADR §2.2):
   - `is_control_assignment BOOLEAN NOT NULL DEFAULT false`;
   - `campaign_id UUID`, backfilled from each row's membership, then `NOT NULL`, `REFERENCES campaign.campaigns(campaign_id)`, immutable (`core.enforce_immutable_columns`, revision 030);
   - `is_primary BOOLEAN NOT NULL DEFAULT false`, derived (never client-authoritative);
   - `assignment_period_kind TEXT NULL` with `CHECK (assignment_period_kind IN ('ongoing', 'dated'))` (the CHECK-on-text form of migration 141's `end_reason`);
   - `revoked_by_membership_id UUID NULL REFERENCES security.campaign_memberships ON DELETE SET NULL` and `revocation_reason TEXT NULL` (`CHECK (revocation_reason IS NULL OR char_length(revocation_reason) BETWEEN 1 AND 1000)`);
   - `is_control_assignment` and `assignment_period_kind` immutable after insert.
2. **Trigger** (`CREATE OR REPLACE` of the scope function, keeping every existing check):
   - set `campaign_id` from the membership when NULL; refuse a supplied value that differs;
   - set `is_primary := (type code = 'primary_controller')`;
   - when `is_control_assignment`, refuse a type other than `primary_controller` or `co_controller`;
   - refuse a `revoked_by_membership_id` of another campaign.
   Existing unguarded inserts (`grant_character_relationship`, `change_character_relationship`, factories, seeds) keep working unchanged because the trigger fills `campaign_id`. The two R01 INSERT steps supply it explicitly (item 9).

   `is_primary` is derived for **every** row, legacy rows included, and the backfill matches what the trigger derives. This follows ADR §2.3 ("maintained by the type trigger"). It also means a later UPDATE never silently changes the value. A legacy `primary_controller` row therefore has `is_primary` true and still never enters the live-primary index, whose predicate requires `is_control_assignment` (D11b). `is_primary` alone never means "primary assignment": every reader pairs it with `is_control_assignment`.
3. **CHECK constraints** (ADR §2.3; all phrased `NOT is_control_assignment OR …` so legacy rows are untouched):
   - kind present exactly when an assignment (`is_control_assignment = (assignment_period_kind IS NOT NULL)`);
   - `ongoing` → both world-time endpoints NULL;
   - `dated` → `effective_from_world_time_id` set;
   - assignment → `expires_at IS NULL` and `timeline_id IS NULL`;
   - `revoked_by_membership_id` and `revocation_reason` only on revoked rows. A revoked assignment may have neither (membership end revokes without them).
4. **Indexes:**
   - replace `ux_membership_character_relationships_active_type` with the same columns and predicate `WHERE revoked_at IS NULL AND NOT is_control_assignment`, **keeping the name** (R01 `UniqueWait` declarations reference it);
   - new `ux_membership_character_relationships_live_primary` on `(campaign_id, character_id) WHERE is_control_assignment AND is_primary AND revoked_at IS NULL`;
   - new `ux_membership_character_relationships_live_assignment` on `(campaign_membership_id, character_id) WHERE is_control_assignment AND revoked_at IS NULL`;
   - supporting `ix_…_campaign_id` and partial `ix_…_revoked_by` indexes.
   - Every name this revision creates (constraints, indexes, trigger) stays within 63 bytes, so PostgreSQL never truncates one. The draft's `membership_character_relationships_revoked_by_membership_id_fkey` is 64 bytes and is renamed, for example to `membership_character_relationships_revoked_by_fkey` (D21).
5. **Comments** on every new column, constraint-bearing behavior and index (the schema-comment reconciliation tests require them).
6. **Downgrade:** refuses with a clear error while any `is_control_assignment` row exists. It never deletes them silently and never lets them become legacy rows that would confer `view_private`. Otherwise it restores the exact previous index, trigger body and columns.
7. **Core metadata** (`persistence/tables/security.py`): the same columns, foreign keys, indexes and comments, so `alembic check` reports no drift. CHECK constraints are **not** declared in Core, following the package convention (`persistence/tables/__init__.py:22-25`): Alembic does not compare them, and D4–D7 and D14 cover them in tests. Leaving them out changes no autogenerate result and nothing either R01 checker reads. The live catalogue reads CHECKs from `pg_constraint`, and the new ones use only built-in immutable functions.
8. **Documentation:**
   - [DATABASE_MODEL](../architecture/DATABASE_MODEL.md) §19.4 (assignment columns and invariants, plus one sentence on item 9) and §7.3, and [DOMAIN_MODEL](../DOMAIN_MODEL.md) §8.4. Each marks `character.character_controllers` as retired by ADR 0021 §2.1.
   - [tables.md](../reference/tables.md) is a name inventory with no per-table columns. It gets:
     - the current revision head, `150_control_assignments`, in its opening paragraph;
     - in the `character_controllers` disposition row, a short statement that the name is retired by ADR 0021 §2.1, that control assignments are marked rows of `security.membership_character_relationships`, and a link to DATABASE_MODEL §19.4.

     Column and index lists stay in DATABASE_MODEL. The earlier wording, "gets the new columns and indexes", was a plan error.
   - [ACCESS_CONTROL](../api/ACCESS_CONTROL.md) R01 S5-E4 section: one sentence under "Tests" naming G1, and stating that the relationship steps supply `campaign_id` and declare the assignment indexes.
9. **R01 relationship declarations (authorized by the 2026-11-26 amendment).** Section 11.3 records why: revision 150 makes the five declarations in section 2.1 fail three checks, at collection (Core) and in both live-catalogue tests. The correction preserves every checker guarantee. It changes `domain/authorization_steps.py`, `tests/r01_pre_write_catalogue.py`, every other declaration, every lock and lock order, the route registries and the manifest **not at all**.
   1. **The two legacy INSERT steps supply `campaign_id`.** `GRANT_RELATIONSHIP_INSERT` and `CHANGE_RELATIONSHIP_INSERT` add `campaign_id=bindparam("campaign")` and `_fk(mcr, "campaign_id", "campaign", CAMPAIGN_ROW_LOCK)`, the `CREATE_GRANT_INSERT` pattern (`access_grant_plans.py:441,458`). The value travels in `AccessPrepared`, which gains `campaign_id: uuid.UUID | None = None`. `prepare_grant_relationship` and `prepare_change_relationship` set it from their `campaign_id` parameter, and `write_grant_relationship` and `write_change_relationship` bind `prepared.campaign_id`. Their signatures and every API caller stay unchanged. (A first plan-time prototype that named `campaign_id` inside the write functions failed with a `NameError` 500; section 11.3.) Both plans already hold that campaign `FOR UPDATE` (`access_grant_plans.py:877,1066`), so no lock is added or moved. The value always equals the membership's campaign because `TARGET_MEMBERSHIP_LOCK` is campaign-bound, so the trigger's equality check cannot fire for these steps. Why not the trigger: the live catalogue refuses an omitted `NOT NULL` column without a default. It cannot see a trigger fill one, and teaching it that would be general trigger analysis.
   2. **The four access-grant steps declare the assignment indexes as never entered.** A new `_OUTSIDE_ASSIGNMENT_INDEXES` holds `UniqueWait` entries for `security.ux_membership_character_relationships_live_primary` and `…_live_assignment`. Each names G1. It is added (set union) to the two INSERT steps' `_COMPETING_RELATIONSHIP_WAIT` and to the two UPDATE steps' `_LEAVES_RELATIONSHIP_INDEX`. The semantics are exact:
      - the INSERTs never set `is_control_assignment`, so it takes its default, false;
      - the trigger reads that column but never sets it, and revision 150 makes it immutable;
      - so the row is outside both predicates and is never a unique-check entry for either index;
      - the UPDATEs set only `revoked_at`. After T02 they close legacy rows only, because assignment ids are refused (section 3.2 item 4), and a legacy row is outside both indexes before and after the update;
      - between T01 and T02 they could also close an assignment row, but only a test can create one. That update *leaves* both indexes, which also never waits.

      The existing named constants keep their meaning and their tests.
   3. **Membership end declares that it leaves the assignment indexes.** `END_REVOKE_RELATIONSHIP` revokes every unrevoked row of the membership, assignment rows included (E20). Its `unique_waits` becomes `_leaves_index(active_type) | _leaves_index(live_primary) | _leaves_index(live_assignment)`, using the existing helper and its existing test name, which G2 extends. Setting `revoked_at` takes an assignment row out of both predicates. The update therefore inserts no index entry and never waits, and a competitor's insert of the same key waits for the end's transaction.
   4. **Trigger pins.** In `RELATIONSHIP_TRIGGERS`, re-pin `enforce_membership_character_relationship_scope` to `md5(prosrc)` of revision 150's body. Add `tr_membership_character_relationships_enforce_immutable` (`_IMMUTABLE_FN`, `events={UPDATE}`, `args=("campaign_id", "is_control_assignment", "assignment_period_kind")`). Add `RELATIONSHIP_INSERT_TRIGGERS` and `RELATIONSHIP_UPDATE_TRIGGERS`, the event-filtered subsets, as `MEMBERSHIP_ROLE_TRIGGERS` is filtered at `membership_role_plans.py:399`. INSERT steps pin the INSERT subset and UPDATE steps the UPDATE subset. The new function body takes no lock: it adds only plain `SELECT`s of the type row and the revoker's membership.

   Plan-time validation (section 11.3) applied exactly this correction to the uncommitted implementation, then restored the bytes. Collection then succeeded with no errors, and all 41 live-catalogue tests passed.

T01 changes no resolver and no reader. Between T01 and T02, only tests can create an assignment row (no writer exists until S02).

### 3.2 T02: the dedicated, clock-aware resolver and every reader

1. **Closed matrix** in `domain/access.py`, beside `BUILTIN_RELATIONSHIP_CAPABILITIES`. `CONTROL_ASSIGNMENT_CAPABILITIES: dict[str, frozenset[str]]` has keys `primary_controller` and `co_controller`. Both get the identical set (OD-2), exactly ADR §2.5 item 2:
   - `character.discover`, `character.view_summary`, `character.view_full`, `character.view_inventory`;
   - `character.control`, `character.edit_mechanical_state`;
   - `character.view_player_profile`, `character.edit_player_profile`.

   It never contains:
   - `canon.edit`, `access.manage`, any world capability;
   - `character.view_private`, `character.view_knowledge`, `character.edit_narrative`, `character.interact`, `character.reveal`;
   - `character.view_public_profile`, `character.assign_control`.

   The matrix is code-only. Assignment rows never read `security.character_relationship_type_capabilities`, so a stray mapping row confers nothing on them. The two profile codes and the two operation codes have no consumer in C11; C12 and C20 add them behind their own gates. A structural test pins that no route consumes them yet.
1a. **A5a's vocabulary guard moves to the matrix (added 2026-11-26, T02 stop; R-17).** `tests/unit/test_player_profiles_structure.py::test_no_controller_capability_vocabulary_exists_in_the_application_or_the_seeds` forbids a quoted `character.view_player_profile` or `character.edit_player_profile` anywhere in `src`, in the seeds and in migration 147. Item 1 requires both codes in the matrix, so the draft fails it. The guard was A5's scope fence, not a permanent rule. The [player-profile design](player-profile-design.md) §2 item 6 and §3 assign "`CONTROL_ASSIGNMENT_CAPABILITIES`, including `character.view_player_profile` and `character.edit_player_profile`" to P03-B, and ADR 0021 §2.5 item 2 puts them in the matrix. The guard is replaced, under the new name `test_the_controller_profile_codes_appear_only_in_the_control_assignment_matrix` (E37), by a narrower one. Nothing else is exempted:
   - **Where the codes may appear.** Every quoted occurrence in `src/dnd_ai/**/*.py` must lie inside the matrix declaration. Occurrences are matched in the raw source, comments and docstrings included, with A5a's existing regular expression. The matrix declaration is the module-level assignment of `CONTROL_ASSIGNMENT_CAPABILITIES` in `domain/access.py`, plus the module-level assignment of each name that its dict values reference (today `_CONTROL_ASSIGNMENT_SET`), located by `ast`. There is no file-wide exemption for `domain/access.py`.
   - **Shape inside it.** Every quoted occurrence there must be an `ast.Constant` element of a set literal. The number of regex matches must equal the number of such constants, so a quoted code in a comment inside the declaration also fails. The codes found must be exactly the two.
   - **Who may name the matrix.** The `src` modules that contain `CONTROL_ASSIGNMENT_CAPABILITIES` are exactly `domain/access.py` (declaration and merge) and `queries/effective_access.py` (the explanation, a display that is never an authorization input). A consumer that iterates the matrix instead of writing a literal is therefore caught too.
   - **Seeds and migrations.** No file under `database/` (every seed and **every** migration, not only 147; `__pycache__` skipped) contains a quoted code. This is wider than A5a's check of migration 147.
   - **Unchanged:**
     - `tests/database/test_character_player_profiles_schema.py::test_no_controller_profile_capability_exists_yet` (no `security.capabilities` row; R-7);
     - the read-rule identifier test (`may_read_player_profile` consults only `has_effective_character_canon_edit`);
     - E27;
     - every other test in the file.

   C12 (profile-authority) narrows or retires E37 when it adds the vocabulary rows and the controller read and edit.
2. **Legacy exclusion.** Add `AND NOT mcr.is_control_assignment` to the `rels` CTE. The legacy matrix and its semantics are otherwise unchanged (R2, R3).
3. **Assignment CTE in the same statement.**
   - **Clock:** factor `perspective_clock`'s SQL into one shared `campaign_clock` CTE; the perspective columns then read it. The statement stays single. *Amended 2026-11-26:* `campaign_clock` and `asgn` are part of the **base** statement on every call, with no opt-in flag. Every access resolution therefore evaluates assignment authority: early checks, `resolve_access_context`, and every final check (R-13). The CTE is named `campaign_clock`, never `clock`, which is already the instant CTE. It reads only the three clock tables, takes no row lock, and its SQL is unchanged from today's `perspective_clock`.
   - **`asgn` CTE:** selects the caller membership's rows that are `is_control_assignment` and `revoked_at IS NULL`, with `campaign_id = :campaign_id`, type active, and the character active and canon (the legacy entity conditions). A row is in effect when its kind is `ongoing`, or its kind is `dated`, the clock key is not NULL and `effective_period @> key`. The interval is half-open: the start is included and the end excluded. An upcoming dated row, and a dated row with no clock, are not in effect (OD-14 "undetermined").
   - **Mapping:** `_access_context_from_row` merges each in-effect row's matrix set into `character_capabilities`, so `has_capability`, discovery (`world_explorer.py:116`) and resource-grant denies apply unchanged. It records the source in a new `AccessContext.control_assignments: Mapping[character_id, ControlAssignmentSource]` field (assignment id, role, kind; default empty).
   - **Clock value:** a new `AccessContext.control_clock_key: int | None` exposes the one clock value the decision used (ADR §2.4 item 1, "one request clock").
3a. **R01 reader classes (added 2026-11-26, T02 stop).** The always-on clock makes three tables inputs of every final check. That is the change R01's post-write rule ("a post-write request must not write a table its own decision reads") must review. Authorized changes, and no others:
   - **Accurate constant.** `AUTHORITY_READER_TABLES` gains exactly `campaign.timelines`, `campaign.timeline_clocks` and `core.world_times`. The existing equality test (`test_r01_authorization_structure.py:99`) is unchanged and must pass. `campaign.campaign_parties` and `campaign.party_memberships` stay opt-in perspective inputs outside the constant, as today.
   - **Reviewed clock class.** `REVIEWED_POST_WRITE_TABLES` gains exactly `campaign.timeline_clocks` and `core.world_times`. `campaign.timelines` is **not** reviewed: no post-write route writes it, so the disjointness check keeps protecting it.
   - **What is exempted, precisely.** A post-write request may write those two tables even though its final statement reads them. In that statement they feed only the `campaign_clock` key, and through it only the `asgn` in-effect test. Its outputs are `character_capabilities[character_id]` entries from the closed matrix, `control_assignments` and `control_clock_key`. A requirement can observe them only by:
     - calling `has_capability(..., character_id=…)` with one of the matrix codes;
     - reading the two control fields;
     - using the perspective component, which reads the same key.

     Nothing else is exempted. The two tables stay protected for every route outside the inventory below.
   - **Why the three current writers are safe.** Each one's final check is `route.canon.edit` then `campaign.canon.edit`. Both predicates use only these inputs:
     - `access is None`, which depends only on the `m` CTE (membership and status);
     - campaign lifecycle (`camp`);
     - `has_capability("canon.edit")` with no target, which reads `role_capabilities` only.

     No clock-derived output reaches either predicate. The closed matrix never contains `canon.edit` or any campaign capability (E26), and `character_capabilities` never enters a targetless check (`access.py:378`). Other paths:
     - **Denies:** they come from `grant_effects`, which the clock never touches.
     - **Revelations:** they are not clock-dependent.
     - **Reveal delegation, world authority and the subject-`gm` source:** none is registered by these routes.
     - **Visibility:** the advance route's `denied_event_ids` comes from grant denies plus lifecycle. It is a domain eligibility input computed from the early context before the write, not a final-check input.
     - **Fallback:** a replay judges `route.canon.edit` only (`test_r01_s4_operation_routes.py:567`).

     Why each write is harmless:
     - **`world-times`:** it inserts a new world time and never changes an existing `sort_key`. No trigger renumbers, and a stored `effective_period` was materialized at its own write. So the route cannot change any clock key or any assignment's effect, even for other callers.
     - **`advance` and `correct`:** they change the key. Their own final statement sees the request's uncommitted key, so the caller's `character_capabilities` may differ from the early check's. That is intended, and no requirement of these routes reads them (E33).
   - **Closing the table-wide scope.** A table-wide class would admit any future post-write writer, for example a controller operation (C20) that writes the clock and whose own decision reads `character.control`. Two structural tests close that:
     - E29 pins `REVIEWED_POST_WRITE_TABLES` to exactly its six tables.
     - E30 pins the inventory: the post-write routes that write either reviewed clock table are exactly the three above; each is `operation_scope` with exactly one dependency, campaign `canon.edit` with no world capability and no Foundry access; and no post-write route writes `campaign.timelines`.

     E32 pins at run time that each of the three registers exactly `route.canon.edit` and `campaign.canon.edit`, with no character, perspective, world, reveal, subject-`gm` or account requirement. A new writer, or a new requirement on one of the three, fails these tests and needs its own review. It is never admitted by the class.
   - **Concurrency.** The snapshot takes no row lock. A reader never waits for a clock writer's `FOR UPDATE` (E35); it sees the committed key. A request judged by an assignment whose effect a concurrent advance ends may therefore commit after the advance if its final statement ran first. That is the accepted R-D1 residual (instant, not commit), exactly as for an account deactivation. C20 decides whether controller operations share-lock the clock (R-16).
   - **Unchanged:** `test_post_write_routes_write_none_of_the_readers_tables_except_the_reviewed_classes` and `test_the_access_management_family_is_not_in_the_post_write_check` (logic, family set and the 156-route pin), the manifest, every lock and lock order, and every declaration.
4. **Readers** (section 2.1), each changed only as stated:
   - `queries/effective_access.py`:
     - the legacy relationship source adds `NOT is_control_assignment`;
     - a new source of kind `control_assignment` (label "Primary controller (ongoing)", "Co-controller (dated)" and so on, plus the character name) lists only in-effect assignments;
     - it uses one shared SQL fragment with the `asgn` CTE, so the panel and the resolver cannot disagree. The portal renders an unknown kind with its generic label (`EffectiveAccessPanel.tsx:13`), so no portal change.
   - `queries/access_overview.py` member relationships: add `NOT is_control_assignment`. The legacy change and revoke actions never see an assignment row.
   - `commands/access_grants.py` and `commands/access_grant_plans.py` legacy change and revoke: an assignment row id is refused exactly like a row of another campaign (the existing non-disclosing 404). It is never revoked, changed or audited by the legacy commands.
   - `api/parties.py` D4-C roster: the legacy relationship test is kept. A caller also qualifies when `access.control_assignments` holds a character that is a current member of the party and is not under a whole-character `campaign.view` deny. Retiring the legacy test waits for the legacy rows (ADR §2.10; P15-C13).
   - `queries/content_preconditions.py` archive block: the legacy condition gains `NOT is_control_assignment`. Any unrevoked assignment, of either kind and whatever its period, also blocks archiving. Archiving would otherwise silently end control, exactly the reason the legacy block exists.
   - `queries/audit_history.py`: no change. It selects by legacy relationship command names, so assignment audit rows (S02 command names) never appear under "Character relationship". A test pins that.
   - Membership end (`memberships.py`, `membership_end_plans.py`): no change. It already revokes every unrevoked row of the ending membership, which frees the primary slot. A test pins that this includes assignment rows.
   - `queries/bootstrap.py`: no change. Perspectives require `character.view_knowledge`, which no assignment confers. A test pins that.
   - `entity_lifecycle.py:241`: no change.
5. **Documentation:** [ACCESS_CONTROL](../api/ACCESS_CONTROL.md) gets a "Control assignments (P03-B)" subsection (sources, matrix, in-effect rule, exclusions, the legacy rule unchanged, the roster and archive effects). [DATABASE_MODEL](../architecture/DATABASE_MODEL.md) §19.7 records resolution order. *Added 2026-11-26:* the owning R01 record is [ACCESS_CONTROL "Authorization timing and the final check (R01 S6)"](../api/ACCESS_CONTROL.md#authorization-timing-and-the-final-check-r01-s6), which the register's R01 section names as authoritative. It gains one paragraph, in the same commit as the constants: the final check reads the campaign clock; the reviewed clock class, with exactly what item 3a exempts and why; the three-route inventory and its tests; and the concurrency residual. The docstrings of both constants and of the disjointness test name the new class and point there. The paragraph is written with the implementation, not before it, so the contract never describes a reviewed class that does not exist. *Added 2026-11-26 (A5a guard):* the "Reserved, not built" bullet of ACCESS_CONTROL's A5a section keeps its A5a sentence. It gains one dated sentence: from P15-C11-S01-T02 the two codes are elements of `CONTROL_ASSIGNMENT_CAPABILITIES`, with no vocabulary row and no consumer, and C12 adds the controller branch. The [player-profile design](player-profile-design.md) records the transition beside A5a's record (committed with this amendment).

## 4. Files

| File | Task | Change |
|---|---|---|
| `database/migrations/versions/150_control_assignments.py` (new) | T01 | Section 3.1 |
| `src/dnd_ai/persistence/tables/security.py` | T01 | Core columns, constraints, indexes |
| `src/dnd_ai/commands/access_grant_plans.py` | T01 | Section 3.1 item 9.1–9.2 (the two INSERT steps and their call sites, `_OUTSIDE_ASSIGNMENT_INDEXES`, the event-filtered trigger subsets) |
| `src/dnd_ai/commands/membership_end_plans.py` | T01 | Section 3.1 item 9.3–9.4 (`END_REVOKE_RELATIONSHIP` waits, `RELATIONSHIP_TRIGGERS` pins and subsets) |
| `tests/factories.py` | T01 | `make_control_assignment` moved here from the storage test file (shared by D, G and E cases and by S02); test-only, never imported by `src` |
| `tests/database/test_control_assignment_storage.py` (new) | T01 | D1–D16, D11b, D16b |
| `tests/database/test_control_assignment_migration.py` (new) | T01 | D17–D21 (retained data, downgrade, untruncated names) |
| `tests/database/test_r01_s5e4_access_grants.py` | T01 | G1 (new test and its positive control), G4 |
| `tests/database/test_r01_s5e3_end_membership.py` | T01 | G2 (two new parametrization ids and their competitors; existing ids unchanged) |
| `src/dnd_ai/domain/access.py` | T02 | Matrix, `rels` exclusion, shared always-on `campaign_clock` CTE, `asgn` CTE, new context fields; `AUTHORITY_READER_TABLES` +3 and `REVIEWED_POST_WRITE_TABLES` +2 with their docstrings (section 3.2 item 3a) |
| `tests/unit/test_r01_authorization_structure.py` | T02 | New E28, E29, E30; the disjointness test's docstring names the clock class. Existing tests unchanged in logic |
| `tests/unit/test_control_assignment_separation.py` (new) | T02 | E31 |
| `tests/database/test_control_assignment_clock_routes.py` (new) | T02 | E32–E35 |
| `tests/database/test_r01_e2_perspective_snapshot.py` | T02 | Permitted adaptation only: `test_one_statement_no_row_lock` asserts the CTE name `campaign_clock` instead of `perspective_clock` |
| `src/dnd_ai/queries/effective_access.py` | T02 | Exclusion plus the assignment source |
| `src/dnd_ai/queries/access_overview.py` | T02 | Exclusion |
| `src/dnd_ai/commands/access_grants.py`, `src/dnd_ai/commands/access_grant_plans.py` | T02 | Refuse assignment row ids in legacy change and revoke |
| `src/dnd_ai/api/parties.py` | T02 | Assignment branch of the D4-C roster rule |
| `src/dnd_ai/queries/content_preconditions.py` | T02 | Archive block |
| `tests/database/test_control_assignment_resolution.py` (new) | T02 | E1–E24 |
| `tests/unit/test_control_assignment_matrix.py` (new) | T02 | E25–E27 (closed matrix, no consumer) |
| `tests/unit/test_player_profiles_structure.py` | T02 | Permitted adaptation only (section 3.2 item 1a): A5a's vocabulary test becomes E37 under its new name, and the module docstring's "no … vocabulary (P03-B)" clause says that the codes are confined to the matrix. Every other test in the file is unchanged |
| Docs: DATABASE_MODEL, DOMAIN_MODEL, tables.md, ACCESS_CONTROL R01 S5-E4 sentence (T01); ACCESS_CONTROL control-assignment subsection, the ACCESS_CONTROL R01 S6 reviewed-clock-class paragraph, DATABASE_MODEL §19.7 (T02); this plan; the register | T01, T02 | As stated |

## 5. Commits and review boundary

- T01: `feat(db): add control-assignment columns and uniqueness to membership character relationships (P15-C11-S01-T01)`, then a records commit (section 11.3 and the T01 register row).
- T02: `feat(access): resolve control assignments through a clock-aware matrix and keep them out of legacy readers (P15-C11-S01-T02)`, then a records commit.
- **Independent review range for S01:** from the commit that adds this plan to T02's records commit. Per the C11 criteria ("Merge after compatibility review"), the review explicitly covers legacy compatibility: R2/R3 and every reader in section 3.2 item 4 behave unchanged for legacy rows.

## 6. Acceptance cases

Fixtures use the existing factories plus a test-only helper, `make_control_assignment(connection, membership, character, role, kind, *, from_time=None, to_time=None)`. It inserts directly, because no writer exists in S01, and must not be importable from `src`. It lives in `tests/factories.py`, because the D, G and E cases and S02 all use it. The draft defined it locally in the storage test file. Its extra keyword arguments for refused shapes may stay.

**T01 (storage):**

| ID | Case | Baseline expectation |
|---|---|---|
| D1 | An ongoing primary assignment inserts with `campaign_id` filled from the membership and `is_primary` true | fails (columns absent) |
| D2 | A supplied `campaign_id` of another campaign is refused; an `UPDATE` of `campaign_id` is refused | fails |
| D3 | An assignment of type `owner`, `viewer`, `portrayer` or `former_controller` is refused | fails |
| D4 | An assignment with no kind, or a legacy row with a kind, is refused | fails |
| D5 | `ongoing` with a start or an end world time is refused | fails |
| D6 | `dated` without a start is refused; `dated` with a start and no end derives `[from, ∞)`; with both, `[from, to)` | fails |
| D7 | An assignment with `expires_at` or `timeline_id` set is refused | fails |
| D8 | A second live primary for the same campaign and character (any membership, either kind) is refused by the live-primary index; after revoking the first it succeeds | fails |
| D9 | The same membership cannot hold a live primary and a live co-controller assignment on one character | fails |
| D10 | Several live co-controllers for one character coexist; a live primary and co-controllers coexist | fails |
| D11 | A membership holds one live legacy `primary_controller` row and one live primary assignment on the same character (legacy uniqueness unchanged) | fails |
| D12 | Two live legacy rows of the same membership, character and type are still refused by `ux_…_active_type`, under its existing name | **guard** (passes at baseline) |
| D13 | Two campaigns on the same timeline each hold their own live primary for one character | fails |
| D14 | `revoked_by_membership_id` of another campaign is refused; `revocation_reason` on an unrevoked row is refused | fails |
| D15 | A revoked assignment with no revoker and no reason is valid (the membership-end shape) | fails |
| D16 | Every pre-existing insert path still works unchanged: the relationship factory, and `grant_character_relationship` and `change_character_relationship` through their commands, produce legacy rows with `campaign_id` set and `is_control_assignment` false | **guard** (the pre-change paths pass at baseline; the new-column assertions are added after the migration) |
| D17 | Upgrade 149→150 on a populated copy: live, revoked, expired, dated, closed-period and timeline-scoped legacy rows keep every pre-existing column byte-identical; `campaign_id` equals the membership's campaign; `is_control_assignment` false; kind NULL | fails |
| D18 | After upgrade, each fixture user's `AccessContext` equals its pre-upgrade value | fails (revision 150 absent) |
| D19 | Downgrade 150→149 with no assignment rows restores the exact previous index definition (`pg_get_indexdef`), trigger body and columns | fails |
| D20 | Downgrade with one assignment row refuses and changes nothing | fails |
| D11b | (added 2026-11-26) A legacy `primary_controller` row of member A has `is_primary` true, and member B's primary assignment on the same character still inserts: a legacy row never occupies the live-primary slot | fails (columns absent) |
| D16b | (added by the draft) Legacy rows from the factory and both unguarded commands have `campaign_id` set and `is_control_assignment` false | fails (columns absent) |
| D21 | (added 2026-11-26) Every constraint, index and trigger name revision 150 creates appears in `pg_catalog` exactly as written, with no 63-byte truncation | fails (revision absent) |

**T01 (R01 declaration evidence, section 3.1 item 9; added 2026-11-26).** Shape and collection checks (G3) are kept apart from the behavioral lock-wait evidence (G1, G2):

| ID | Case | Kind | Baseline expectation (at `7281d6c`) |
|---|---|---|---|
| G1 | `test_r01_s5e4_access_grants.py::test_a_legacy_relationship_write_never_waits_on_an_assignment_index`, the test G1's `UniqueWait` entries name. It runs on two connections with no route locks, so the index alone decides. Parametrized over the four access-grant steps (`GRANT_RELATIONSHIP_INSERT`, `CHANGE_RELATIONSHIP_INSERT`, `CHANGE_RELATIONSHIP_REVOKE_OLD`, `REVOKE_RELATIONSHIP`) × the two new indexes. Connection B holds an uncommitted assignment with the overlapping key: for live-primary, a primary assignment by another membership on the same character; for live-assignment, an assignment by the same membership on the same character. Connection A, under `SET LOCAL lock_timeout = '5s'`, executes the step's own `statement` with real binds on a legacy `primary_controller` row. For an INSERT that is a new row; for an UPDATE it revokes a committed row. A completes without `LockNotAvailable`. For the INSERT steps the reverse order holds too: A first, uncommitted; then B completes under the same timeout. Both commit, and both rows exist | behavioral (index wait) | fails (columns absent) |
| G1-control | Same module, `test_the_assignment_index_harness_detects_a_real_wait`: the same harness, with A inserting a **second assignment** with the same key while B's is uncommitted, raises `LockNotAvailable` (SQLSTATE 55P03) for each index. Without this control G1 could pass vacuously | behavioral (positive control) | fails (columns absent) |
| G2 | `test_r01_s5e3_end_membership.py::test_an_update_leaving_a_partial_unique_index_never_waits_for_a_competing_insert` gains ids `live_primary` and `live_assignment`. For those ids only, the test first commits an ongoing primary assignment of `e.membership` on `e.character`. The competitor, started while the end is parked at its audit insert, is: for `live_primary`, a primary assignment by another open membership on `e.character`; for `live_assignment`, a co-controller assignment of `e.membership` on `e.character`. Existing pattern: the competitor is blocked by the end's pid, the end returns 200, and then the competitor completes with no error. The docstring states that the `live_primary` competitor waits on the index entry of the updated row, and the `live_assignment` competitor on the membership row lock that the end holds `FOR UPDATE`. Existing ids and the shared `Member` fixture are unchanged | behavioral (route race) | fails (columns absent) |
| G3 | Shape: `uv run pytest tests --collect-only -q` reports no collection error, and both `test_the_declarations_hold_against_the_live_catalogue` tests pass. These checks prove that the declarations match the catalogue, not wait behavior | shape | collection errors in 47 modules with the draft (section 11.3) |
| G4 | `test_r01_s5e4_access_grants.py`: a relationship created through the grant route, and one through the change route (each keyed and unkeyed), has `campaign_id` equal to the route campaign and `is_control_assignment` false. Every existing grant and change route test passes unchanged | behavioral (route) | fails (columns absent) |

**T02 (resolution and readers):**

| ID | Case | Baseline expectation (at T01's records commit) |
|---|---|---|
| E1 | An in-effect ongoing primary confers exactly the matrix set: `character.control` yes; `view_private`, `view_knowledge` no; no campaign capability | fails (the assignment row is read as a legacy primary, so `view_private` is present) |
| E2 | A co-controller confers the identical set (OD-2) | fails |
| E3 | An ongoing assignment with no clock confers exactly the matrix set (OD-14) | fails (the legacy rule confers the legacy set instead) |
| E4 | A dated assignment with no clock confers nothing (undetermined) | fails |
| E5 | Dated, clock inside `[from, to)` confers; clock equal to `from` confers; clock equal to `to` does not; clock before `from` (upcoming) does not | fails |
| E6 | Branch timeline without its own clock: the parent's clock bounded at the branch point decides; parent time after the branch point is never used | fails |
| E7 | An assignment in campaign A confers nothing in campaign B on the same timeline (no inheritance; T1 and T25 resolution parts) | fails |
| E8 | A revoked assignment, an ended membership, an archived or non-canon character, or an inactive type confers nothing | fails for the type and canon parts; the others are guards |
| E9 | A whole-character `campaign.view` deny suppresses the character from discovery and `has_capability` despite an assignment (§2.9) | fails (no assignment source yet) |
| E10 | A legacy primary row and an assignment for the same membership each keep their own sets; the union is visible through `has_capability`; revoking the assignment leaves the legacy rights | fails |
| E11 | Legacy rows are unchanged: R2 (rights) and R3 (future-dated, no clock) | **guard** |
| E12 | The assigned character is discoverable through `api/world_explorer` | fails |
| E13 | The context exposes `control_assignments` (id, role, kind) and `control_clock_key`; the statement count per snapshot stays one | fails |
| E14 | `tests/database/test_access_snapshot_differential.py` passes unchanged (its corpus has no assignment rows) | **guard** |
| E15 | Effective access lists an in-effect assignment as kind `control_assignment` with its label and never as a character relationship; a dated row with no clock is not listed | fails |
| E16 | The access overview's member relationships omit assignment rows and still list legacy rows | fails |
| E17 | Legacy revoke and change of an assignment row id return the non-disclosing 404, write nothing and audit nothing, through the command and through each route | fails |
| E18 | D4-C roster: an in-effect assignment on a current party member qualifies; a dated-undetermined one does not; a denied character does not; the legacy branch still qualifies | fails |
| E19 | Archive is refused for a character with an unrevoked dated assignment whose period has an end; it is allowed after revocation | fails |
| E20 | Membership end revokes the member's assignment rows, freeing the primary slot for a new assignment | **guard** for revocation; the slot part fails until T01 |
| E21 | Audit history never shows assignment audit rows under character relationships | **guard** |
| E22 | Bootstrap offers no perspective from an assignment | fails (the legacy read confers `view_knowledge`) |
| E23 | A stray `character_relationship_type_capabilities` row (for example `primary_controller` → `canon.edit`) confers nothing on an assignment | fails |
| E24 | A legacy-revoke of an assignment row and the assignment's own resolution agree: the row stays live and in effect | fails |
| E25 | Unit: the matrix keys are exactly the two types, the sets are identical, and contain exactly ADR §2.5 item 2 | fails (no matrix) |
| E26 | Unit: no excluded code (section 3.2 item 1) is in either set | fails |
| E27 | Structural: no module under `src/dnd_ai/api` or `src/dnd_ai/commands` passes `character.control`, `character.edit_mechanical_state`, `character.view_player_profile` or `character.edit_player_profile` to `has_capability` or a requirement | **guard** |

**T02 (R01 reader classes, section 3.2 item 3a; added 2026-11-26).** E28–E31 are structural or unit checks, which prove shape and separation. E32–E35 are behavioral database tests.

| ID | Case | Kind | Baseline expectation (at `34215f2`) |
|---|---|---|---|
| E28 | `test_r01_authorization_structure.py::test_the_base_statement_reads_the_campaign_clock`: `_authority_snapshot_sql(instant="fresh", with_world=False, with_reveal=False)` names `campaign.timelines`, `campaign.timeline_clocks` and `core.world_times` and contains the `campaign_clock` CTE. No opt-in flag adds or removes them. The existing equality test passes with the constant +3 | structural | fails (the clock is opt-in) |
| E29 | `…::test_the_reviewed_post_write_classes_are_exactly_the_six_tables`: `REVIEWED_POST_WRITE_TABLES` equals `core.entities`, `campaign.sessions`, the two revelation tables, `campaign.timeline_clocks` and `core.world_times` | structural | fails (four tables) |
| E30 | `…::test_the_post_write_writers_of_the_reviewed_clock_tables_are_exactly_the_three_clock_routes`: from the manifest, the post-write routes whose `command_writes` include `campaign.timeline_clocks` or `core.world_times` are exactly `POST …/clock/advance`, `POST …/clock/correct` and `POST …/world-times`. Each is `operation_scope` with exactly one dependency: `campaign_capability` `canon.edit`, `world_capability` null, `allow_foundry_access` false. No post-write route writes `campaign.timelines` | structural (route inventory) | **guard** (holds at baseline) |
| E31 | `tests/unit/test_control_assignment_separation.py`: build an `AccessContext` with no role capabilities, every matrix and legacy relationship code in `character_capabilities` for one character, a non-empty `control_assignments` and a `control_clock_key`, and wrap it in an `AuthoritySnapshot`. `route_capability_requirement(capability_code="canon.edit", …)` and `canon_edit_requirement` both refuse, and `has_capability(code)` with no target is false for every matrix code. With `canon.edit` in `role_capabilities` both pass. Their result is identical for every combination of `control_assignments`, `control_clock_key` and `character_capabilities` | unit (capability separation) | fails (no control fields) |
| E32 | `tests/database/test_control_assignment_clock_routes.py`: spy on `AuthorizationPlan.finalize`. For advance, correct and world-times, keyed and unkeyed, the requirement names are exactly `["route.canon.edit", "campaign.canon.edit"]`. None sets `perspective`, `world_id`, `reveal`, `gm_subject` or `account` | behavioral (requirements) | **guard** |
| E33 | Same file: the clock writer's own final check. A GM, with `canon.edit` from the role, holds a dated assignment `[t1, t2)` and an upcoming dated assignment `[t2, ∞)` on two characters, with the clock at t1. Advance to t2 returns 200. The finalize snapshot (spied) has `control_clock_key` = key(t2), the first assignment absent from `control_assignments` and the second present. The clock, event and audit rows are committed. Correct back to t1: 200, with the snapshot reversed. When the GM's role lapses before the final statement (the `test_r01_s4_operation_routes.py:364` pattern), correct and advance are refused and persist nothing, whatever assignments are in effect | behavioral (own decision) | fails (no control fields) |
| E34 | Same file: another member's assignments follow the routes. Member P has the two dated assignments of E33.<br>- With no clock: both undetermined (absent).<br>- First advance to t1, which creates the clock row: the first in effect.<br>- Advance to t2: the first ended, the second in effect.<br>- Correct to t1: the first again.<br>- Creating a world time between t1 and t2 through the route changes neither `control_assignments` nor `control_clock_key`.<br>- An ongoing assignment of P is in effect throughout. | behavioral (route effect) | fails |
| E35 | Same file: no new wait. An advance runs uncommitted on connection A, holding the clock row `FOR UPDATE`. On B, under `SET LOCAL lock_timeout = '2s'`, `read_authority_snapshot` completes without `LockNotAvailable` and returns the committed `control_clock_key`, while A's own snapshot returns the new key. After A commits, B returns the new key | behavioral (concurrency) | fails (no `control_clock_key`) |
| E36 | Unchanged, apart from the permitted CTE-name adaptation: `test_r01_s4_operation_routes.py`, `test_api_campaign_clock.py`, `test_api_clock_cause.py`, `test_api_world_time.py`, `test_campaign_clock_concurrency.py`, `test_world_time_concurrency.py`, `test_r01_e2_perspective_snapshot.py` (its clock cases still equal the Python resolver), `test_r01_e2_ai_routes.py` and both existing reader tests in `test_r01_authorization_structure.py` | **guard** | passes |
| E37 (added 2026-11-26, A5a guard) | `tests/unit/test_player_profiles_structure.py::test_the_controller_profile_codes_appear_only_in_the_control_assignment_matrix`, exactly as section 3.2 item 1a states: confined to the matrix declaration, set elements only, two matrix readers, nothing under `database/`. `test_character_player_profiles_schema.py::test_no_controller_profile_capability_exists_yet` passes unchanged beside it | structural (scope transition) | fails: no matrix declaration. A5a's original test passes at the baseline and fails on the draft; that failure was the stop |

**Test-first evidence.** Write each task's cases first and run them at that task's baseline. Record which fail as designated and which pass as guards. A case that fails for a reason of the test itself is corrected in the test, never by changing the expectation; record that.

## 7. Verification

Sections 7 and 11.1 describe the completed slice work. The original handoff called for a local full run per task. For remaining work, use the [Phase 15 verification policy](../DEVELOPMENT.md#113-phase-15-verification) and [checkpoint requirements](#122-c11-checkpoint-merge-requirements).

From `C:\Users\nemes\dnd_ai` (PowerShell; the local PostgreSQL 18 server and `.env` as for focused runs):

1. Focused:
   - T01: `uv run pytest tests/database/test_control_assignment_storage.py tests/database/test_control_assignment_migration.py -q`, plus every existing test file that touches the table. Find them with `rg -l "membership_character_relationship|make_membership_character_relationship|character-relationships" tests`. The search covers the R01 relationship files; run these explicitly as well: `test_r01_s5e4_access_grants.py`, `test_r01_s5e4_access_races.py`, `test_r01_s5e3_end_membership.py`, `test_r01_s5e3_end_races.py`, `test_r01_s5e3_end_interactions.py`, `test_r01_s5f_keyed_cross_family_races.py`, `test_api_access_grants.py` and `tests/unit`. G3 also needs `uv run pytest tests --collect-only -q` with no errors.
   - T02: adds `test_control_assignment_resolution.py`, `tests/unit/test_control_assignment_matrix.py`, `test_access_snapshot_differential.py`, `test_api_effective_access.py`, `test_api_access_overview.py`, `test_api_party_roster.py`, `test_character_relationship_concurrency.py`, `test_r01_s5e3_end_membership.py`, `test_supersession_publish_preconditions.py`, and the files the same search finds. *Added 2026-11-26:* `tests/unit/test_r01_authorization_structure.py`, `tests/unit/test_control_assignment_separation.py`, `tests/database/test_control_assignment_clock_routes.py`, and the E36 files. *Added 2026-11-26 (A5a guard):* `tests/unit/test_player_profiles_structure.py` and `tests/database/test_character_player_profiles_schema.py`.
2. Obtain broad suite coverage from final checkpoint PR CI.
3. Non-pytest checks: `uv run ruff format --check`, `uv run ruff check`, `uv run mypy src`, `uv lock --check`, `alembic check` (as [DEVELOPMENT §6](../DEVELOPMENT.md#6-testing) states it), `uv run python scripts/check_documentation.py`, `git diff --check`.
4. Portal: no portal file changes, so no portal run is required. If any portal file changes, stop (section 11.1).

**Mutation probes** (restore exact bytes, compare hashes; each must fail at least one named case):

| Probe | Mutation | Must fail |
|---|---|---|
| M1 | Drop `AND NOT is_control_assignment` from the replaced legacy index | D11 |
| M2 | Make the live-primary index ignore `is_primary` | D10 |
| M3 | The trigger stops filling `campaign_id` | D1, D16 |
| M4 | Remove the `rels` exclusion | E1, E22 |
| M5 | Treat a dated row with no clock as in effect | E4 |
| M6 | Use a closed interval (`[]`) for the dated check | E5 |
| M7 | Read the timeline's own clock only (no branch fallback) | E6 |
| M8 | Remove the assignment branch from the roster rule | E18 |
| M9 | Add `character.view_knowledge` to the co-controller set | E2 or E25 |
| M10 | Drop the archive assignment condition | E19 |
| M11 (T01, added 2026-11-26) | Remove `_OUTSIDE_ASSIGNMENT_INDEXES` from `GRANT_RELATIONSHIP_INSERT` | G3: collection fails with `needs a UniqueWait` (Core) |
| M12 (T01) | Remove the two new `_leaves_index` entries from `END_REVOKE_RELATIONSHIP` | G3: the end-membership live-catalogue test. The module still imports, which records that only the live check counts predicate columns |
| M13 (T01) | Remove `campaign_id` and its FK binding from `CHANGE_RELATIONSHIP_INSERT` | G3: the access-grants live-catalogue test (`omitted NOT NULL column campaign_id`) |
| M14 (T01) | Drop `is_control_assignment` from the live-primary index predicate (migration and Core both, so the database tests run) | G1 (live-primary, INSERT ids) and D11b |
| M15 (T02, added 2026-11-26) | Remove `campaign.timeline_clocks` and `core.world_times` from `REVIEWED_POST_WRITE_TABLES` | The existing disjointness test, naming exactly the three clock routes; E29 |
| M16 (T02) | In a byte-restored copy of `tests/r01_route_manifest.json`, add `campaign.timeline_clocks` to the `command_writes` of `POST /campaigns/{campaign_id}/sessions/{session_id}/start` | E30. The disjointness test still passes, which records that the table-wide class alone would admit the writer |
| M17 (T02) | Make a targetless `has_capability` also consult the union of `character_capabilities` | E31 |
| M18 (T02) | Make `campaign_clock` and `asgn` opt-in again (present only with `with_perspective`) | E28 and E3 or E5 |
| M19 (T02) | Remove `core.world_times` from `AUTHORITY_READER_TABLES` | The existing reader-equality test |
| M20 (T02, A5a guard, added 2026-11-26) | Add a module-level `CONTROLLER_PROFILE_READ: Final = "character.view_player_profile"` to `domain/access.py`, outside the matrix declaration | E37, naming `domain/access.py` and the line. E27 still passes, which records that `domain/access.py` has no blanket exemption and that E27 alone would not catch this |
| M21 (T02) | Add `_CONTROLLER_READ = "character.view_player_profile"` to `queries/player_profiles.py` | E37 (E27 still passes: `queries` is outside its scope) |
| M22 (T02) | Append a comment line with a quoted `character.edit_player_profile` to one seed file | E37, naming the seed |
| M23 (T02) | Create a temporary file under `database/migrations/versions/` containing a quoted code, then delete it | E37, naming the file (A5a checked only migration 147) |
| M24 (T02) | Add a comment with a quoted code inside the `_CONTROL_ASSIGNMENT_SET` declaration | E37 (the match count no longer equals the set elements) |
| M25 (T02) | Import `CONTROL_ASSIGNMENT_CAPABILITIES` into `queries/player_profiles.py`, with no literal | E37 (the matrix readers) |

## 8. Authorization, disclosure, isolation and outcomes

- **Authorization.** An assignment confers only the closed matrix, and only while in effect, in its own campaign. It confers no campaign capability, no perspective and no private or narrative read. Denies win (§2.9). The legacy matrix is unchanged.
- **Disclosure.** The new explanation source names the role, kind and character, which the caller already discovers through the assignment. Nothing new reaches any other member. Legacy commands refuse assignment ids with the existing non-disclosing 404.
- **Isolation.** `campaign_id` is denormalized, verified and immutable; resolution also requires `campaign_id = :campaign_id`. Two campaigns on one timeline never share an assignment (E7, D13).
- **One clock per decision.** The clock is resolved inside the single authority statement and exposed as `control_clock_key`. The D4-C roster's party-membership test still uses its own membership clock read. That test is not a control decision, and the residual is recorded (section 10, R-6). *Added 2026-11-26:* the clock routes' own final statement reads the request's uncommitted clock, so their `control_clock_key` is the post-write value; none of their requirements reads it (E32, E33). A concurrent clock change is seen only once committed (E35; R-16).
- **Draft preservation, retry identity, refusals, unknown outcomes, navigation, focus, announcements.** Not applicable: S01 has no route, command or user interface. These are planned for the writers in S02.
- **Late responses.** Not applicable (no client).

## 9. Intermediate states

- After T01 and before T02: the columns and indexes exist; no writer exists; legacy readers would misread an assignment row, but only tests create one. T02 must land, and S01 must be independently reviewed, before S02 exposes any writer (S02's stated prerequisite).
- After T02: assignments resolve correctly, but nothing creates them until S02-T01.

## 10. Decisions (routine; recorded)

- **R-1, storage form.** Kind is TEXT with a CHECK, following migration 141's `end_reason`. The ADR names a "lookup value"; a two-value closed set with no display metadata does not need a lookup table. No ENUM.
- **R-2, index name kept.** The replaced legacy index keeps `ux_membership_character_relationships_active_type`, so its existing R01 `UniqueWait` entries stay valid. *Amended 2026-11-26:* keeping the name was necessary but not sufficient. The two new unique indexes, the omitted `NOT NULL` column and the changed trigger also reach the five R01 declarations on the table (R-10).
- **R-3, trigger fills `campaign_id`.** Unguarded insert paths, factories and seeds need no change. *Amended 2026-11-26:* the two R01 INSERT steps supply it explicitly (R-10).
- **R-10, R01 relationship declarations (2026-11-26).** Correct the five declarations as section 3.1 item 9 states, and change neither checker:
  - Every new `UniqueWait` entry states what the step really does: never enters the index (G1), or leaves it (G2).
  - Each is backed by behavioral evidence. G1-control shows that the G1 harness can detect a wait.
  - Rejected alternatives:
    - adding entries only to satisfy collection (nominal);
    - excluding indexes by predicate in the Core or live checker (general predicate analysis, which would weaken a checked guarantee);
    - accepting trigger-filled `NOT NULL` columns in the live checker (trigger analysis);
    - making `campaign_id` nullable (contradicts ADR §2.2).
- **R-11, `is_primary` on every row.** Derived from the type for legacy rows too (section 3.1 item 2; ADR §2.3). Readers pair it with `is_control_assignment`.
- **R-12, CHECKs not in Core.** This follows the package convention (`persistence/tables/__init__.py:22-25`). Tests cover them; neither autogenerate nor R01 depends on Core CHECKs.
- **R-13, always-on assignment resolution (2026-11-26).** Assignment and clock resolution is part of the base statement on every call, not an opt-in. Rejected alternative, explicit opt-in (for example `with_control`):
  - every early-check and final-check path that can consult a character capability would have to opt in. That is the `require_campaign_capability` dependency (146 route uses), `resolve_access_context`'s nine direct callers, the 33 character-targeted `has_capability` calls, and the character-targeted final-check requirements, such as `view_tier_requirement` in `character_public_profile.py`;
  - an omission is silent. It drops the matrix rights from discovery, reads and final checks without an error, and lets an early check and its final check disagree;
  - a test against omission would itself have to enumerate every consumer, which is a larger and weaker guard than E28–E31.

  An opt-out only for the clock routes inverts the same risk and still needs the review in item 3a, so it is rejected too. Cost: the base statement gains one small recursive CTE over the campaign's timeline chain, no lock and no second statement (E13, E35).
- **R-14, reviewed clock class (2026-11-26).** `campaign.timeline_clocks` and `core.world_times` join `REVIEWED_POST_WRITE_TABLES`, with the argument, inventory and tests of section 3.2 item 3a. `campaign.timelines` joins the reader constant only. The class is table-wide because the existing mechanism is. E29, E30 and E32 narrow it in effect to the three reviewed routes and their two role-only requirements, without changing the existing disjointness test.
- **R-15, constant accuracy (2026-11-26).** The constant names every table the base statement reads. The opt-in perspective-only tables (`campaign.campaign_parties`, `campaign.party_memberships`) stay outside it, as today: no post-write family route registers a perspective requirement, and E32 pins that for the clock routes. This plan does not widen that pre-existing scope.
- **R-16, concurrency residual (2026-11-26).** No lock is added: the snapshot reads the clock by MVCC. A request authorized by an assignment that a concurrent clock change ends may commit after that change if its final statement ran first (R-D1). No route consumes the control codes in C11 (E27). C20 decides, in its own plan, whether controller operations share-lock the clock row, and it must review item 3a's inventory if any of them writes a clock table.
- **R-4, safe downgrade.** The downgrade refuses while assignment rows exist instead of deleting them or letting them become privileged legacy rows.
- **R-5, matrix merge.** In-effect assignment capabilities merge into `character_capabilities`, so every existing consumer (`has_capability`, discovery, denies) applies them. The source is kept separately for explanations and the roster.
- **R-6, roster clock.** The roster's party-membership predicate keeps its own clock read; only the control half uses the snapshot's clock.
- **R-7, profile and operation codes.** They are in the matrix as the ADR states, with no vocabulary row and no consumer until C12 and C20 (E27 pins this).
- **R-17, A5a's guard is a scope fence, narrowed (2026-11-26).** A5a's "no controller vocabulary" test enforced A5's boundary ("A5 adds no … vocabulary, matrix entry or grant path. These belong to P03-B"). It was not an architectural rule: the A5 design gives the matrix to P03-B, and ADR 0021 §2.5 item 2 lists the codes. Section 3.2 item 1a narrows it to the matrix declaration. The alternative, renaming the codes or building them from fragments to evade a regular expression, would keep the test green while it detected nothing, so it is rejected. Exempting `domain/access.py` as a whole is rejected too, because it would admit a consumer beside the matrix (M20).
  - **No operational adoption.** At plan time (draft tree, 2026-11-26) the codes reach no decision:
    - the only `src` occurrences are the two set elements and a backticked docstring mention in `domain/player_profiles.py`;
    - no route, dependency, requirement, `has_capability` call, grant catalogue, deny list or seed names them, and `security.capabilities` has no row for them;
    - the read rule consults only `has_effective_character_canon_edit`;
    - the generic consumers of `character_capabilities` each test their own named codes: discovery (`world_explorer.py:116`, the discover codes), bootstrap (`character.view_knowledge`) and `has_capability` itself (exact code membership).
  - **Display only.** The effective-access explanation lists all eight matrix codes as held through `control_assignment`. Lacking a vocabulary row, the two profile codes display as their codes. That describes what the resolver holds; it is not an authorization input and discloses no profile content. C12 adds the rows and their display names.
- **R-8, archive.** Any unrevoked assignment blocks archiving, whatever its period, because the period can be in effect later.
- **R-9, entity conditions.** Assignment resolution uses the legacy entity conditions (character active and canon). Draft player characters (P03-C, OD-5) are not widened here.

No owner decision blocks S01.

## 11. Handoffs

### 11.1 Sonnet implementation instructions

**T01**
1. Confirm that HEAD equals `origin/phase15/completion`, the worktree is clean, and HEAD is the planning commit. Confirm the Alembic head is still `149_reservation_fk_deferrable` and that the section 2.1 facts for the table, trigger and index hold. Report any difference before implementing.
2. Write D1–D20 first. Run them at the baseline; record designated failures and guards (D12, D16's pre-change part).
3. Implement section 3.1 only, in the section 4 T01 files.
4. Run the section 7 focused set and relevant non-pytest checks. Report a failed first run and any rerun separately.
5. Run M1–M3 with byte restoration and hash comparison.
6. Commit with the T01 subject and push. Record in section 11.3 and the T01 register row (actual SHAs and runs), then commit and push the records.

**T01 continuation after the 2026-11-26 amendment** (the worktree holds the draft; section 11.3):
1. Confirm HEAD is still `7281d6c84b5f4767a94f323acf2adf12b7ce6077` and equals `origin/phase15/completion`. Confirm the worktree holds exactly the draft files listed in section 11.3, plus this amended plan, and nothing else. Do not reset, clean or recreate the draft.
2. Commit this plan amendment alone first (stage only this file) as `docs: amend the P15-C11-S01 plan for the R01 relationship declarations (P15-C11-S01-T01)`. Push it.
3. Test first, for the added cases. Write D11b, D21, G1, G1-control, G2's two ids and G4, and move `make_control_assignment` to `tests/factories.py`.
   - **Baseline run:** run the added cases at `7281d6c` in a temporary detached worktree (`git worktree add --detach <scratch path> 7281d6c…`, with the new and changed test files copied in), then remove that worktree. The main worktree is never reset or stashed. Each case is expected to fail because the columns are absent.
   - **Draft schema, before item 9:** run G1, G1-control, G2 and G4 in the main worktree with a temporary, byte-restored copy of the two plan modules that only lets them import. G1, G1-control and G2 are expected to pass already, because they test the schema's wait behavior, not the declarations. G3 is expected to fail.
   - Record every result. Never commit the temporary copy.
4. Make the section 3.1 item 9 changes and the name fix in item 4, then the documentation in item 8.
5. Run the section 7 focused set (T01, including G3) and relevant non-pytest checks.
6. Run M1–M3 and M11–M14, restoring bytes and comparing hashes.
7. Commit the implementation with the T01 subject (unchanged) and push. Then commit and push the records (section 11.3 and the T01 register row).

**T02**
1. Revalidate:
   - HEAD equals origin and the worktree is clean;
   - T01's records commit `34215f242ac3f2b110b541d4a5e78718bc80da91` and the T02 amendment commit after it are present;
   - section 2.1's reader list still matches. Run `rg -n "membership_character_relationships" src` and stop if a new production reader appears that section 3.2 does not cover;
   - (2026-11-26) the "R01 reader tables" row of section 2.1 still holds: the constants' contents, the 156-route pin, and the three clock-table writers and their requirements.
2. Write E1–E37 first; run them at the baseline and record fails and guards (E11, E14, E20's revocation part, E21, E27, E30, E32 and E36 are guards).
3. Implement section 3.2 only, including items 1a and 3a and the item 5 documentation.
4. Run the section 7 focused set (T02) and relevant non-pytest checks.
5. Run M4–M10 and M15–M25.
6. Commit with the T02 subject and push, then record and push the records commit.

**Permitted test adaptations (each named in the record):**
- a test that pins the Alembic head revision;
- schema-comment and table-inventory tests that enumerate columns or indexes;
- the D4-C structural test, if it pins the function body rather than its single caller;
- `tests/access_reference.py` **only** if the differential corpus has to include an assignment row, which it should not;
- (T01, 2026-11-26) the two new ids and their competitor branches in the end-membership "leaves" test (G2), and moving `make_control_assignment` into `tests/factories.py`;
- (T02, 2026-11-26) `test_r01_e2_perspective_snapshot.py::test_one_statement_no_row_lock` asserting the CTE name `campaign_clock` instead of `perspective_clock`. The single-statement and no-row-lock assertions stay, and so does every other line of that file. The clock-only prototype broke no other test in the files it ran (section 11.3);
- (T02, 2026-11-26) the docstring of the disjointness test naming the clock class. Its code, family set and route-count pin stay unchanged;
- (T02, 2026-11-26, A5a guard) in `tests/unit/test_player_profiles_structure.py`, replacing `test_no_controller_capability_vocabulary_exists_in_the_application_or_the_seeds` with E37 exactly as section 3.2 item 1a states, and adjusting the module docstring's vocabulary clause. The record names the old and new test ids. No other test in that file, and no other A5 test, changes.

- (T02, 2026-11-26, schema-version boundary; owner-authorized after the third stop) in `tests/database/test_control_assignment_migration.py::test_d17_d18_upgrade_preserves_legacy_rows_and_access_contexts`: T02's production resolver reads revision-150 columns (`is_control_assignment`, `campaign_id`, `assignment_period_kind`, `effective_period`), so it cannot run against the revision-149 database that D18's "before" side uses. The test reads the revision-149 side with `tests/access_reference.reference_resolve_access_context` (the frozen pre-R01-S1 multi-statement resolver: it names no revision-150 column, shares no SQL with the production statement and reads the database state itself) and the post-upgrade side with the production `resolve_access_context`. It compares the legacy access fields explicitly (`user_id`, `campaign_id`, `campaign_membership_id`, `timeline_id`, `role_capabilities`, `character_capabilities`, `grant_effects`, `campaign_lifecycle_status`, `revelations`) and does not compare the additive control fields, which it asserts empty instead. It asserts the expected non-empty legacy capabilities on both sides (live, open-ended dated and own-timeline rows confer their built-in sets; revoked, expired, closed-period and other-campaign rows confer nothing) and the refusal of a member of campaign Two in campaign One, so two empty or equally wrong contexts cannot pass. It runs under `real_relationship_policy`, so the reference and production sides apply the same policy. D17's stored-row assertions are unchanged. The reference resolver, production code and every other test are unchanged. A mutation of the production resolver's legacy semantics (dropping the closed-period exclusion) fails this test (MD18).

No other expectation changes. The section 3.1 item 9 edits are production changes authorized by this plan, not test adaptations.

**Stop conditions:**
- an API route, command writer or portal change becomes necessary;
- any legacy guard (D12, D16, E11, E14, E20, E21) fails;
- an R01 declaration changes beyond section 3.1 item 9 (the five relationship steps, `RELATIONSHIP_TRIGGERS` and its two subsets, and the two call sites' `campaign` bind);
- `domain/authorization_steps.py` or `tests/r01_pre_write_catalogue.py` would have to change, or a lock would have to be added, removed or reordered;
- after item 9, either live-catalogue test reports any problem, or another declaration's does;
- G1-control does not raise `LockNotAvailable` (the harness cannot observe a unique wait), or a G1 or G2 case shows a wait the declaration does not describe;
- any existing grant, change, revoke or end-membership route test changes outcome;
- a production reader of the table outside section 3.2 appears;
- the single-statement property cannot be kept;
- (T02, 2026-11-26) any of the following:
  - a post-write route other than the three in section 3.2 item 3a writes `campaign.timeline_clocks` or `core.world_times`, or any post-write route writes `campaign.timelines`;
  - one of the three registers any requirement besides `route.canon.edit` and `campaign.canon.edit`;
  - the reader constant must name any table besides the three, or the reviewed set must gain any table besides the two;
  - `test_r01_authorization_structure.py`'s existing reader or disjointness test needs a change beyond its constants and the named docstring;
  - E35 shows a wait;
  - E33 shows a clock route refused, or a decision changed, by its own clock write;
  - the perspective results in `test_r01_e2_perspective_snapshot.py` change;
- (T02, 2026-11-26, A5a guard) any of the following:
  - E37 can pass only with a wider exemption than section 3.2 item 1a (another module, another declaration, a file-wide exemption, or codes built to evade the pattern);
  - a module other than the two matrix readers needs `CONTROL_ASSIGNMENT_CAPABILITIES`;
  - a profile code would need a `security.capabilities` row, a seed, a migration, a grant or deny catalogue entry, or a consumer;
  - `test_no_controller_profile_capability_exists_yet` or the read-rule identifier test fails;
  - any of M20–M25 passes E37;
- the ADR contract appears to need changing.

Report and stop; do not adapt the contract.

No PR, no S02 work, no consumers, no browser/AX checks, no acceptance.

### 11.2 Independent review boundary

Use targeted checks for this boundary under the [Phase 15 verification policy](../DEVELOPMENT.md#113-phase-15-verification).

The plan commit through T02's records commit. The review includes the compatibility review the C11 criteria require: legacy rights, the legacy index name and semantics, and every reader in section 3.2 item 4 for legacy rows. It also covers the section 3.2 item 1a scope transition of A5a's guard (R-17).

### 11.3 Implementation record

**T01 stop (Sonnet, 2026-11-25; recorded by Opus, 2026-11-26).** Baseline `7281d6c84b5f4767a94f323acf2adf12b7ce6077`. Sonnet's uncommitted draft:
- `database/migrations/versions/150_control_assignments.py` (new);
- `src/dnd_ai/persistence/tables/security.py`;
- `tests/database/test_control_assignment_storage.py` and `tests/database/test_control_assignment_migration.py` (new);
- `docs/DOMAIN_MODEL.md`, `docs/architecture/DATABASE_MODEL.md` and `docs/reference/tables.md`.

Its evidence as reported, preserved here:
- **Test first:** 20 of 22 cases failed at the baseline (17 storage cases on `UndefinedColumn`; 3 migration cases on the absent revision). D12 and the pre-change part of D16 passed as guards.
- **After the draft:** 21 implemented cases pass (D1–D20 and D16b).
- **Not yet run:** broader collection is blocked, so there is no focused-set, full shard, non-pytest or mutation evidence.

Sonnet stopped on "an R01 declaration other than the named index changes". The two new unique indexes in Core metadata make `WriteStep` validation raise at import for `insert_relationship` (`…_live_primary needs a UniqueWait`), which breaks collection of 47 test modules.

**Opus investigation (2026-11-26; no commit, every experiment byte-restored and hash-checked).**
- *Core check, reproduced.* `import dnd_ai.commands.access_grant_plans` raises for the INSERT steps. `membership_end_plans` imports, because Core counts index key columns only and the revoke steps set only `revoked_at`.
- *Live check, observed.* A temporary copy that only lets the module import (placeholder waits on the two INSERT steps) left exactly two failing live-catalogue tests out of 41 catalogue tests. Every problem was on the five relationship steps:
  - the three UPDATE steps lack waits for both new indexes, because `revoked_at` is a predicate column under `pg_depend`;
  - both INSERT steps omit `NOT NULL campaign_id`, which has no default;
  - the scope trigger's pinned hash no longer matches;
  - the new `tr_membership_character_relationships_enforce_immutable` is unpinned on the UPDATE steps.
- *Proposed correction, validated.* Section 3.1 item 9, applied temporarily in full:
  - `pytest tests --collect-only` collected 11,390 tests with no error;
  - all 41 catalogue tests passed;
  - the focused R01, access-grant, storage and unit run is recorded below.

  Both plan modules were restored byte for byte (SHA-256 `4923b21c…` and `bde46b5d…` before and after).
- *Draft findings outside the stop.*
  - The 64-byte FK name (section 3.1 item 4).
  - `tables.md` still states revision head 149 and lists columns in a disposition row (item 8).
  - The local factory (section 6).
  - D16 exercises only the unguarded commands; G4 adds the R01 route paths.

*Focused run under the prototype* (local PostgreSQL 18, serial pytest; investigation evidence, not T01 verification):
- **First prototype:** `test_r01_s5e4_access_grants.py`, `test_r01_s5e4_access_races.py`, `test_r01_s5e3_end_membership.py`, `test_api_access_grants.py`, both draft storage files and `tests/unit` gave **89 failed, 2,713 passed, 5 skipped**.
  - 88 failures were in the grant and change routes. They were a `NameError` 500 from the prototype's own call-site edit (it named `campaign_id` inside the write functions).
  - The 89th was `tests/unit/test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production`. It also fails with no prototype applied, because the local environment's allowed-origins value contains an extra tunnel origin. It is environmental and unrelated to C11.
- **Corrected prototype** (`AccessPrepared.campaign_id`, as item 9.1 now states):
  - the four R01 and access-grant files gave **371 passed, 5 skipped**;
  - storage, migration and `tests/unit` gave **2,430 passed, 1 failed** (the same environmental `test_config` case).

  The plan modules were byte-restored after each run.
- **Not run:** a full shard run, the non-pytest checks and mutation probes. G1, G1-control, G2, G4, D11b and D21 do not exist yet.

**T01 implementation (Sonnet, 2026-11-26).**

- **Commits.** The plan amendment is `305588bc11af7591a9bd18223c82718dd4f2b22a`. The implementation is `5b5b22d3650f756e2477d5b504c18bae0caf50a2`. The records commit follows it. The baseline was `7281d6c84b5f4767a94f323acf2adf12b7ce6077` (HEAD and `origin/phase15/completion`, clean apart from the draft and the amended plans).
- **Files.** `database/migrations/versions/150_control_assignments.py`; `persistence/tables/security.py`; `commands/access_grant_plans.py` and `commands/membership_end_plans.py` (item 9 only); `tests/factories.py` (`make_control_assignment`, `relationship_type_id`); the storage and migration test files; `test_r01_s5e4_access_grants.py` (G1, G1-control, G4); `test_r01_s5e3_end_membership.py` (G2); DATABASE_MODEL, DOMAIN_MODEL, `tables.md`, ACCESS_CONTROL. No change to `domain/authorization_steps.py`, `tests/r01_pre_write_catalogue.py`, any other declaration, any lock or lock order, any route, command writer or portal file.
- **Test first.**
  - *Original cases, baseline `7281d6c`, before the draft:* 20 of 22 failed (17 storage cases on `UndefinedColumn`, 3 migration cases on the absent revision). D12 and the pre-change part of D16 passed as guards. 21 cases passed on the draft (D1–D20 and D16b).
  - *Added cases, temporary detached worktree at `7281d6c` (removed afterwards):* all 18 failed. D11b, the 8 G1 ids, the 2 G1-control ids, the 4 G4 ids and the 2 G2 ids failed on the absent columns (`is_control_assignment`, `campaign_id`); D21 failed on the absent revision.
  - *Draft schema with a temporary import-only copy of the two plan modules* (placeholder `UniqueWait`s on the two INSERT steps; SHA-256 `4923b21c…` and `bde46b5d…` before and after, restored byte for byte): D11b, G1 (8), G1-control (2), G2 (2 ids) and G4 (4) passed, 17 in all, as the plan expected. D21 failed because the 64-byte FK name was truncated. Both live-catalogue tests failed (G3). `pytest tests --collect-only` with the unmodified draft had failed with 47 collection errors (the stop).
  - No expectation was changed. No case failed for a reason of the test itself.
- **Implementation.** Section 3.1 items 1–9 as written: the migration (columns, backfill, trigger, CHECKs, indexes, comments, refusing downgrade), Core columns, foreign keys, indexes and comments (no CHECKs, R-12), `AccessPrepared.campaign_id` set by both prepare functions and bound as `prepared.campaign_id`, `_OUTSIDE_ASSIGNMENT_INDEXES` on the four access-grant steps, the two new `_leaves_index` entries on `END_REVOKE_RELATIONSHIP`, the re-pinned scope trigger, the new immutable pin and `RELATIONSHIP_INSERT_TRIGGERS` and `RELATIONSHIP_UPDATE_TRIGGERS`, the FK rename to `membership_character_relationships_revoked_by_fkey`, and the item 8 documentation.
- **Implementation details the plan left open.**
  - The scope function's campaign check is `ELSIF v_campaign_id IS NOT NULL AND NEW.campaign_id <> v_campaign_id`. The first version compared with `IS DISTINCT FROM`, and an UPDATE of a row whose membership no longer exists (left by tests that clean up with `session_replication_role = replica`) then raised, because the membership's campaign was NULL. The earlier checks of this function tolerate such rows. Two existing tests, `test_api_npc_authoring.py::test_a_published_npc_shows_players_identity_but_never_gm_notes` and `test_relationship_capability_defaults.py::test_revoking_the_relationship_removes_the_perspective_on_the_next_call`, failed in the first focused run with exactly that message and passed after the change. The pinned `md5(prosrc)` is `91065820eeab803c9a42a13511a93523` (the draft's first body was `75fe763b…`).
  - `is_primary` is derived and backfilled for every row (item 2, R-11), so D17 asserts it equals the type for legacy rows.
- **Permitted adaptations.** Two, both named in the plan: the two new ids and their competitor branches in the end-membership "leaves" test (G2), and the move of `make_control_assignment` into `tests/factories.py`. No test pins the Alembic head revision, and no schema-comment or table-inventory test needed a change.
- **Focused set (T01).** `pytest tests --collect-only`: 11,408 tests, no collection error (G3). Both `test_the_declarations_hold_against_the_live_catalogue` tests pass. After the final code, the storage, migration, access-grants and end-membership files together gave 287 passed, 5 skipped. An earlier serial run of the 68 files the section 7 search finds plus the R01 relationship files, `test_api_access_grants.py` and `tests/unit` gave 4 failed, 4,843 passed, 5 skipped. The 4 failures were:
  - `tests/unit/test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production`, which fails in this local environment with no C11 change (an extra allowed origin; reported, not changed). It passed in the shard run;
  - the two tests above, fixed as described;
  - `test_api_characters_inventory_only.py::test_a_revoked_grant_closes_the_inventory_again`: a blanket `UPDATE security.resource_grants SET revoked_at = now()` meets orphaned grants (their membership no longer exists) left in the shared session database by earlier tests, and `enforce_resource_grant_scope()` refuses. It fails identically, in the same file order, in a detached worktree at `305588bc` (the baseline code), so it is not caused by C11. It passed in the shard run.
- **Full shard run.** `uv run python scripts/run_sharded_tests.py`, on the final executable code (before the mutation probes, which were restored): **first run 11,401 passed, 6 skipped, 1 failed**, 11,408 collected and executed, 28m04s. The failure was `tests/database/test_r01_s5d_invitation_routes.py::test_a_revoke_that_holds_the_invitation_first_makes_the_acceptance_wait_then_refuses_it[unkeyed]` (shard 3): the gate was "not reached after 15.26s", with no backend non-idle. No cause is claimed. **Rerun, reported separately:** that test (both ids) alone passed, and the whole file passed (59 passed). No second full run was made.
- **Non-pytest checks.** `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`, `alembic check` (a freshly migrated throwaway database: no drift; one head, `150_control_assignments`), `scripts/check_documentation.py` and `git diff --check` all pass.
- **Mutation probes** (every edit byte-restored; SHA-256 of the five touched files compared before and after, identical each time):

| Probe | Failed (as required) |
|---|---|
| M1 | D11 (D12, the guard, still passed) |
| M2 | D10 |
| M3 | D1, D16, D16b |
| M11 | collection: `WriteStep 'insert_relationship': unique index …live_assignment needs a UniqueWait` (G3 Core) |
| M12 | the end-membership live-catalogue test; the module still imports |
| M13 | the access-grants live-catalogue test |
| M14 | D11b and G1 (`live_primary`, all four access-grant steps) |

- **Stop conditions.** None applied after the amendment. No legacy guard failed (D12 and D16 pass). No declaration other than item 9 changed. G1-control raised `LockNotAvailable` for both indexes. No route test changed outcome.
- **CI.** Pending the checkpoint PR. No browser or AX work.

**T02 stop (Sonnet, 2026-11-26; recorded by Opus, 2026-11-26).** Baseline `34215f242ac3f2b110b541d4a5e78718bc80da91` (HEAD and `origin/phase15/completion`, clean). Sonnet made no T02 change. Section 3.2 needs campaign-clock data (`campaign.timelines`, `campaign.timeline_clocks`, `core.world_times`) in the base single-statement reader. Naming them in `AUTHORITY_READER_TABLES` makes the post-write disjointness test flag advance, correct and world-times, and the plan did not authorize a reviewed-class change. Sonnet stopped on that.

**Opus investigation (2026-11-26; prototype evidence, not T02 verification).** No commit. Every temporary change was byte-restored: `domain/access.py` SHA-256 `14fe0374…78ae` before and after each run. The temporary probe test was deleted, and `git status` was clean afterwards.
- **Prototype.** Clock only, no `asgn`: today's `perspective_clock` SQL moved into the base statement as `campaign_clock`, exposed as a `control_clock_key` column, and the constant gained the three tables.
  - `tests/unit/test_r01_authorization_structure.py`: the reader-equality test passed with the +3 constant. The disjointness test failed with exactly three offenders: `POST …/clock/advance` and `POST …/clock/correct` (`campaign.timeline_clocks`) and `POST …/world-times` (`core.world_times`). 12 passed, 1 failed. That reproduces the stop.
  - **Adding `campaign.timeline_clocks` and `core.world_times` to the reviewed set** (not `campaign.timelines`): that file, `test_r01_s4_operation_routes.py`, `test_api_campaign_clock.py`, `test_campaign_clock_concurrency.py`, `test_api_world_time.py`, `test_access_snapshot_differential.py`, `test_r01_e2_perspective_snapshot.py` and `test_r01_e2_ai_routes.py` gave **281 passed, 1 failed**. The failure was `test_r01_e2_perspective_snapshot.py::test_one_statement_no_row_lock`, which asserts the CTE name `perspective_clock` (now a permitted adaptation). The perspective result cases all passed.
  - **Concurrency probe** (two connections, committed fixture of `test_campaign_clock_concurrency.py`): with an advance uncommitted on A, B's statement under `lock_timeout = '2s'` completed and returned the committed key, `144000`. A's own statement returned its uncommitted key, `432000`, and still held `canon.edit` from the role. After A committed, B returned `432000`. 2 passed.
- **Decision-path trace** for the three routes (entry, scope, locks, writes, final check) is summarized in section 2.1 and section 3.2 item 3a.
- **Not run:** `asgn`, the matrix, E1–E36, a full shard run, the non-pytest checks and mutation probes.

**T02 second stop (Sonnet, 2026-11-26; recorded by Opus, 2026-11-26).** The amendment commit `364e1074e71aea902334d07f1da7d35b378f80be` was HEAD and origin. Sonnet's uncommitted T02 draft was in the worktree, and Opus preserved it untouched: no reset, clean, stash or commit. As Sonnet reported it:
- E1–E35 pass on the draft.
- A focused and unit run gave 2,429 passed, with two failures:
  - `tests/unit/test_player_profiles_structure.py::test_no_controller_capability_vocabulary_exists_in_the_application_or_the_seeds` (offender `domain/access.py`);
  - the known environmental `tests/unit/test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production`.
- A baseline clock audit-count anomaly, which passed in isolation, remains **unexplained**.
- No full shards, final static checks, mutation series or implementation commit.

Sonnet stopped because the existing guard conflicts with section 3.2 item 1 and E25.

**Opus investigation (2026-11-26; prototype evidence, not T02 verification).** The investigation found that the guard is A5's scope fence and that nothing in `src` adopts the codes (R-17). Every temporary edit was byte-restored. SHA-256 before and after:
- `test_player_profiles_structure.py` `c896fd36…`;
- the draft `domain/access.py` `dda5bc72…`;
- `queries/player_profiles.py` `9d3544a3…`;
- `database/seeds/core.source_types.yaml` `6e00f366…`.

The temporary migration file was deleted, and `git status` showed the same 15 draft entries afterwards.
- **Reproduced:** A5a's test on the draft failed with `offenders = ['domain/access.py']`.
- **Narrowed guard (section 3.2 item 1a), temporarily in place of A5a's test.** That file plus `tests/unit/test_control_assignment_matrix.py` on the draft gave **250 passed**.
- **Test first:** with the 364e107 `domain/access.py` swapped in, the guard failed on "exactly one module-level matrix declaration".
- **`test_no_controller_profile_capability_exists_yet`** (database) passed on the draft.
- **Probes** (script numbering differs; mapped to section 7):

| Plan probe | Result |
|---|---|
| M20 | E37 failed (`domain/access.py:239`); E27 passed |
| M21 | E37 failed (`queries/player_profiles.py:23`); E27 passed |
| M22 | E37 failed (the seed path) |
| M23 | E37 failed (the temporary migration path) |
| M24 | E37 failed (match count) |
| M25 | E37 failed (matrix readers); E27 passed |

A further shape, a second module-level set that the matrix references and that holds an existing code, passed E37, E25 and E27. It declares no new code and stays inside the declaration rule, so it is an accepted shape, not a probe.
- **Not run:** E37 as committed test code, a full shard run, the non-pytest checks and the M4–M10 and M15–M19 series. The audit-count anomaly was not investigated here.

**T02 third stop (Sonnet, 2026-11-26; owner-authorized adaptation).** HEAD and origin `a7f813ca81e293d3e4648ce6804d25d599b242ed`. On the draft, with E37 in place, the first full shard run gave **11,470 passed, 6 skipped, 1 failed** (11,477 collected, 33m31s): `test_control_assignment_migration.py::test_d17_d18_upgrade_preserves_legacy_rows_and_access_contexts` (shard 4), `UndefinedColumn: mcr.is_control_assignment`, because the new resolver read a revision-150 column on the revision-149 database before the upgrade. That run is **not** relabelled as passing. The adaptation is the schema-version-boundary bullet of the permitted-adaptation list above.

**T02 implementation (Sonnet, 2026-11-26).**

- **Commits.** Original baseline `34215f242ac3f2b110b541d4a5e78718bc80da91` (T01 records). Plan amendments `364e1074e71aea902334d07f1da7d35b378f80be` (R01 reader classes) and `a7f813ca81e293d3e4648ce6804d25d599b242ed` (A5a guard narrowed to the matrix). Implementation `2cab2bd0a6771d027bd59e1e0c5c1e77cc28764c`, which also carries the schema-version-boundary adaptation and its plan amendment (owner-authorized after the third stop). The records commit follows it.
- **Files.** Production: `domain/access.py` (`CONTROL_ASSIGNMENT_CAPABILITIES`, `ControlAssignmentSource`, `AccessContext.control_assignments` and `control_clock_key`, the shared `CAMPAIGN_CLOCK_CTE` and `control_assignments_in_effect_from_sql`, the `rels` exclusion, the `asgn` CTE, `_PERSPECTIVE_CTES` removed in favour of `campaign_clock`, the two constants and their docstrings); `queries/effective_access.py`, `queries/access_overview.py`, `queries/content_preconditions.py`, `commands/access_grants.py`, `commands/access_grant_plans.py`, `api/parties.py`. No change to any lock or lock order, R01 declaration, route, manifest, `domain/authorization_steps.py`, `tests/r01_pre_write_catalogue.py` or the reference resolver. Tests: `test_control_assignment_resolution.py`, `test_control_assignment_clock_routes.py`, `tests/unit/test_control_assignment_matrix.py`, `test_control_assignment_separation.py` (new); E28-E30 in `test_r01_authorization_structure.py`; E37. Docs: ACCESS_CONTROL (section 3y, the R01 S6 reviewed-clock-class paragraph, the A5a sentence), DATABASE_MODEL section 19.7, this plan.
- **Permitted adaptations (each named).**
  1. `test_r01_e2_perspective_snapshot.py::test_one_statement_no_row_lock`: asserts the CTE name `campaign_clock` instead of `perspective_clock` (same test id).
  2. The docstring of `test_post_write_routes_write_none_of_the_readers_tables_except_the_reviewed_classes` names the clock class (same id; logic, family set and the 156-route pin unchanged).
  3. A5a guard: `tests/unit/test_player_profiles_structure.py::test_no_controller_capability_vocabulary_exists_in_the_application_or_the_seeds` is replaced by `test_the_controller_profile_codes_appear_only_in_the_control_assignment_matrix` (E37), and the module docstring's vocabulary clause is adjusted. No other test in that file changed. `test_character_player_profiles_schema.py::test_no_controller_profile_capability_exists_yet` is unchanged and passes.
  4. Schema-version boundary: `test_control_assignment_migration.py::test_d17_d18_upgrade_preserves_legacy_rows_and_access_contexts` (same id) reads the revision-149 side with `reference_resolve_access_context` and the post-upgrade side with the production resolver, compares the legacy access fields explicitly, asserts the expected non-empty capabilities and a refusal on both sides, asserts the additive control fields empty, and runs under `real_relationship_policy`. D17's stored-row assertions are unchanged. See the permitted-adaptation list in section 11.1 for the reasoning.
- **Test first.**
  - *E1-E36 at the baseline,* with a temporary import-only shim appended to `domain/access.py` (the matrix constant and the source dataclass only; SHA-256 `14fe0374…78ae` before and after, restored byte for byte). Three cases were corrected in the test itself, never in an expectation: E12 (it passed at the baseline because the legacy reading also confers discovery, so it now uses a dated assignment with an end), E22 (the member needed the player role for bootstrap to list the campaign) and E35 (the plan must be created after the transaction begins). Final baseline result: 28 database cases failed as designated (resolution and clock-route files), E28 and E29 failed, the 16 E31 ids failed on the absent control fields. Guards that passed: E11, E20 (revocation and slot), E21, E27, E30, E32 (6 ids), E33's two lapse cases. E25 and E26 passed only because of the shim (without it the modules do not import).
  - *E14 and the E36 files at the baseline* (shim in place): 290 passed, 1 failed. The failure was `test_api_clock_cause.py::test_an_identical_retry_replays_and_a_changed_input_conflicts` (`assert 16 == 2`, an audit-row count). That whole file passed alone (20 passed). **Unexplained; no cause is claimed.**
  - *E37:* run with `domain/access.py` replaced by `git show 34215f2:src/dnd_ai/domain/access.py`, it failed with "exactly one module-level matrix declaration"; restored (SHA-256 `dda5bc72…df068e` before and after); on the draft E37 plus the matrix tests gave 250 passed.
- **Focused and unit runs.**
  - *Draft before E37 (already reported):* 2,429 passed, 2 failed: the old A5a test (the stop) and the environmental `tests/unit/test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production` (an extra allowed origin; reported, not changed).
  - *Final code:* the 73 files of the section 7 set (the files the search finds plus the named R01, clock, E36, storage and migration files), `tests/unit` and `test_character_player_profiles_schema.py`: **5,113 passed, 5 skipped, 1 failed, 1 error** (22m12s). The failure is the same environmental `test_config` case. The error is `fixture 'app_read_write_engine' not found` for `test_character_player_profiles_schema.py::test_the_runtime_roles_can_read_the_profile_and_every_write_is_refused_by_the_database` in that combined invocation; that file alone passes (27 passed), and it passed in the full run. No cause is claimed for the combined-invocation error.
- **Full shard runs** (`uv run python scripts/run_sharded_tests.py`), reported separately:
  - *First run (draft with E37, before the schema-boundary adaptation):* **11,470 passed, 6 skipped, 1 failed**, 11,477 collected and executed, 33m31s. The failure was `test_control_assignment_migration.py::test_d17_d18_upgrade_preserves_legacy_rows_and_access_contexts` (shard 4): `UndefinedColumn: mcr.is_control_assignment`, because the new resolver read a revision-150 column on the revision-149 database before the upgrade. This is **not** a passing run and is not relabelled.
  - *Second run (final executable code, alone on the machine, sequential):* **11,471 passed, 6 skipped, 0 failed**, 11,477 collected and executed, 31m29s (shards 3,373 / 2,687 / 2,500 / 2,911 passed). The only difference from the first run is the D17/D18 test, which now passes.
- **Non-pytest checks** on the final code: `ruff format --check`, `ruff check`, `mypy src` (300 files), `uv lock --check`, `scripts/check_documentation.py` and `git diff --check` pass. `alembic check` on a freshly migrated throwaway database returns 0 (one head, `150_control_assignments`).
- **Mutation probes** (every edit byte-restored; SHA-256 of the touched files, the manifest and the migration directory listing compared before and after, identical each time):

| Probe | Failed (as required) |
|---|---|
| M4 | E1 (both roles) and E22 |
| M5 | E4. A first attempt, deleting only the `IS NOT NULL` test, **survived**: `NULL @> x` is already not true, so it is an equivalent mutant and not a kill. The recorded mutation treats a dated row with no clock as in effect |
| M6 | E5 (`equal-to-to`) |
| M7 | E6 |
| M8 | E18 (two cases) |
| M9 | E25 and E26 and E2 |
| M10 | E19 (`dated-with-end`) |
| M15 | the existing disjointness test (the three clock routes) and E29 |
| M16 | E30 (the disjointness test still passes, which records that the table-wide class alone would admit the writer) |
| M17 | E31 |
| M18 | E28 and E5 (`inside`) |
| M19 | the existing reader-equality test and E28 |
| M20 | E37 (E27 still passed) |
| M21 | E37 (E27 still passed) |
| M22 | E37 |
| M23 | E37 (the temporary migration file was deleted afterwards) |
| M24 | E37 |
| M25 | E37 (E27 still passed) |
| MD18 (added by the schema-boundary authorization) | D17/D18: dropping the closed-period exclusion from the production legacy `rels` read fails the comparison |

- **Stop conditions.** The third stop (the D17/D18 test) was authorized and resolved as stated. None other applied: no legacy guard failed, no declaration, lock or manifest changed, the reviewed set holds exactly the six tables and the reader constant exactly the three added, E35 showed no wait, E33 showed no refusal from the route's own clock write, the perspective results are unchanged, and no M20-M25 probe passed E37.
- **CI.** Pending the checkpoint PR. No browser or AX work.
- **Luna's S01 ranges.** T01 implementation with its plan amendment: `7281d6c84b5f4767a94f323acf2adf12b7ce6077` to `5b5b22d3650f756e2477d5b504c18bae0caf50a2` (amendment `305588bc11af7591a9bd18223c82718dd4f2b22a`), T01 records `34215f242ac3f2b110b541d4a5e78718bc80da91`. T02 implementation: `34215f242ac3f2b110b541d4a5e78718bc80da91..2cab2bd0a6771d027bd59e1e0c5c1e77cc28764c` (with the amendments `364e1074…` and `a7f813ca…`). Combined S01: `7281d6c84b5f4767a94f323acf2adf12b7ce6077..<T02 records SHA>`, covering legacy compatibility, the section 3.1 item 9 declarations, the section 3.2 item 3a reader classes and the item 1a A5a guard transition.

### 11.4 Independent review of S01 T01, T02 and combined (Codex, 2026-11-26)

Reviewed T01 `7281d6c84b5f4767a94f323acf2adf12b7ce6077..5b5b22d3650f756e2477d5b504c18bae0caf50a2`, T02 `34215f242ac3f2b110b541d4a5e78718bc80da91..2cab2bd0a6771d027bd59e1e0c5c1e77cc28764c`, and combined S01 `7281d6c84b5f4767a94f323acf2adf12b7ce6077..0785c8526450f290984d349bc83d9d0f7acea106`. The specified ancestry holds, including amendments `305588bc11af7591a9bd18223c82718dd4f2b22a`, `364e1074e71aea902334d07f1da7d35b378f80be` and `a7f813ca81e293d3e4648ce6804d25d599b242ed`. `phase15/completion`, `HEAD` and origin agree at `0785c8526450f290984d349bc83d9d0f7acea106`; the worktree was clean before review. Changes stay within the T01/T02 implementation and their declared plan amendments/records.

**Verdicts.** T01: **PASS WITH VERIFICATION LIMITS**. T02: **PASS WITH VERIFICATION LIMITS**. Combined S01: **PASS WITH VERIFICATION LIMITS**, including the required legacy compatibility review. No scoreable implementation finding was identified; the original T01 invitation gate-timeout, T02 first-run schema-version failure, baseline clock audit-count anomaly, and all recorded reruns remain distinct history. The T02 schema-boundary adaptation resolves the pre-upgrade production-reader access without changing production behavior; the revision-149 side uses the frozen, independent reference resolver.

**T01 review.** Revision 150 adds six columns, backfills `campaign_id` from each membership and `is_primary` from the type, then enforces `campaign_id NOT NULL` and its campaign FK. The trigger keeps the existing world, membership, timeline, grantor and period checks; it derives `campaign_id`/`is_primary`, rejects a supplied campaign mismatch and non-controller assignment types, and checks revoker campaign. Its `v_campaign_id IS NOT NULL` guard preserves the earlier behavior for rows whose related membership/character was removed only after FK/trigger bypass; ordinary cross-campaign rows are rejected. D1/D2 and existing regressions discriminate those cases. Assignment-only partial indexes enforce one live primary per campaign/character and one live assignment per membership/character; `is_primary` being true on legacy primary rows cannot place them in either index. The legacy unique index retains its name and applies the original key/predicate to legacy rows. D17/D18 preserve all stored legacy fields and compare meaningful legacy contexts and refusals across revisions. Downgrade refuses while any assignment row exists; otherwise the migration tests compare the restored schema shape, trigger body and data. D21 checks created names against PostgreSQL's 63-byte limit and confirms catalogue names.

The amended R01 declaration work is bounded: legacy INSERTs explicitly bind campaign under their existing campaign lock; `UniqueWait`s name both assignment indexes as excluded by immutable/default-false assignment fields; trigger pins cover event-specific scope/immutability behavior. G1 covers four legacy grant/change steps against both uncommitted assignment index keys and reverse order for inserts. G1-control proves both indexes produce a real lock timeout for a competing assignment. G2 observes membership-end's real request and competitor waits while the assignment is revoked. G3 collection and both live-catalogue declaration checks passed in review. These declarations do not claim legacy inserts can wait on the assignment indexes.

**T02, amendments and compatibility.** The always-on `campaign_clock` and `asgn` remain in the one-statement access resolver. Ongoing assignments work without a clock; dated assignments require one, use the effective branch-bounded campaign clock, and use the half-open interval. E1–E24 exercise capability sets, visibility/deny, source presentation, legacy command refusals, roster/archive/membership-end behavior, bootstrap separation, and the remaining relationship-table consumers. The legacy `rels` path and every legacy consumer retain their old predicate/rights while excluding assignments; `is_primary` alone never classifies an assignment. The closed matrix matches ADR 0021 for both roles and excludes private/knowledge, canon, world, reveal and assignment-management rights. Profile and game capabilities are reserved values in the matrix only: structural tests prevent route/command authorization use, and E37 keeps quoted codes confined to the matrix declaration, two named matrix readers and no seed/migration. E37's regex/AST checks plus M20–M25 discriminate the specified literal and indirect uses; they are a scope tripwire, not proof against arbitrary future code construction.

The R01 clock amendment is consistent with the reader contract: the reader constant adds exactly the three tables named by the base statement; only `timeline_clocks` and `world_times` join the exact reviewed set because those are the only clock tables written by the three inventoried post-write routes. E30/E32 pin their writer and role-only `canon.edit` requirement sets. The closed matrix and targetless `has_capability` behavior prevent clock-derived character capabilities from authorizing advance/correct/world-times themselves. E33/E34 exercise own-write and other-member clock changes; E35 demonstrates no reader wait on an uncommitted clock update. The documented concurrent-clock residual is snapshot ordering: a read can use the committed key and its request can commit after a concurrent advance. This honors the accepted no-row-lock, statement-snapshot contract (R-D1); it does not claim commit-time serialization. The later controller-operation lock choice remains with C20 (R-16). No design-contract inconsistency remains after the amendments.

D17/D18's reference side uses the frozen multi-statement resolver and SQL that names no revision-150 columns. It explicitly checks populated legacy capability sets, denied/absent access, unchanged legacy columns and contexts, and empty additive assignment fields; MD18 detects a production legacy-period regression. The shared legacy capability predicate is unchanged by T02, and the expected-capability assertions keep the comparison from passing on two empty contexts. The production resolver is used only after upgrade.

**Independent verification and run history.** The focused invocation assembled for this review completed with 5,044 passed, 5 skipped, 2 failures and 1 fixture error. The failures were (a) the recorded environment-specific `test_config` extra `trycloudflare` origin and (b) `test_a_revoked_grant_closes_the_inventory_again`, whose blanket cleanup hit an orphan resource-grant fixture; the latter is already documented as reproducing on the T01 baseline, so it is not attributed to C11. The fixture error was `test_player_profile_api.py::test_the_read_works_for_the_actual_runtime_database_role`; it did not receive its `app_read_write_engine` fixture in that combined invocation. `pytest --fixtures-per-test` shows the fixture comes from `tests/database/conftest.py`; the exact test passed alone and when paired with `tests/unit`. The previously recorded combined focused error was in a different profile-schema test using the same fixture. Root cause is **not established**; consequence is limited to that test not running in those combined invocations. It does not show a product failure, and the recorded final full backend run includes and passes these tests. No fixture/test-runner correction is justified by current evidence; keep the invocation anomaly open and distinct from the separate environmental config failure.

The clock/E36 supplement ran 8 files: 265 passed, 1 failure, the documented clock audit-count assertion `16 == 2`; the full `test_api_clock_cause.py` file passed alone (20 tests), so the anomaly remains unexplained. The direct storage, migration, resolution and clock-route subset passed 68 tests, including D17/D18. The two live-catalogue tests passed (2/2); `pytest tests --collect-only -q` completed without collection errors. `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`, documentation check and `git diff --check` passed. Final-run `alembic check` and shard evidence remain the separately recorded implementation evidence: 11,471 passed, 6 skipped, no failures on the final code. The first full run's schema-version failure is not relabelled. No full shard was repeated.

**Limits and readiness.** No CI run exists yet; CI is pending the checkpoint PR. No browser/AX or consumers were run. C11 still requires the C11 integration head to pass D1–D21, G1–G4, E1–E37, F1–F33 and H1–H22, one full backend shard run and non-pytest checks on that executable code, then exact-head CI. This is not checkpoint acceptance. S01's independent-review prerequisite for S02 is now satisfied; S02 must still revalidate its stated contracts at its own start.

## 12. C11 checkpoint coordination

### 12.1 Order, prerequisites and shared files

- **Order.** S01-T01, S01-T02, then **S01 independent review**, then S02-T01, S02-T02. T02 depends on T01's columns. S02-T01 may not start before S01 is independently reviewed; that is S02's stated prerequisite ([register](work-register.md#p15-c11-s02)), not a scheduling choice. S02-T02 follows S02-T01 because it extends the same authority resolver and routes.
- **S02 planned ahead of its prerequisite.** The [S02 plan](p15-c11-s02-control-changes-plan.md) is prepared now. Its section 2 lists the S01 contracts it relies on. At S02-T01 start, Sonnet revalidates them against the reviewed S01 code. If an S01 correction changes one of them, S02 stops and returns to Opus.
- **Shared files.**
  - `src/dnd_ai/domain/access.py`: S01-T02 (matrix, `asgn`), S02-T01 (owner and GM authority CTE), S02-T02 (delegation source).
  - `src/dnd_ai/persistence/tables/security.py`: S01-T01; S02-T02 (delegation table).
  - `src/dnd_ai/commands/access_grant_plans.py`: S01-T01 (relationship declarations, section 3.1 item 9) and S01-T02 (refusing assignment ids). `src/dnd_ai/commands/membership_end_plans.py`: S01-T01 only. S02's writers declare their own steps on this table, so they reuse `RELATIONSHIP_UPDATE_TRIGGERS` and `RELATIONSHIP_INSERT_TRIGGERS` and the waits on the two assignment indexes.
  - `src/dnd_ai/domain/access.py` reader constants and `tests/unit/test_r01_authorization_structure.py`: S01-T02 (section 3.2 item 3a); S02-T02 adds its delegation table to `AUTHORITY_READER_TABLES` (S02 section 2.2 item 6).
  - Migrations: `150` (S01-T01), `151` (S02-T02). Each task revalidates the next free revision.
  - R01 registries and the generated manifest: S02-T01, S02-T02.
  - Docs: ACCESS_CONTROL, DATABASE_MODEL, tables.md, operations.md, this register.
  - Each later task revalidates its own baseline: HEAD equals origin, the worktree is clean, the previous task's records commit is present, and the plan's section 2 facts for its files still hold.

### 12.2 C11 checkpoint merge requirements

**Draft PR ready to open.** The [owner-approved Phase 15 amendment](../DEVELOPMENT.md#113-phase-15-verification) supersedes the former requirement for a passing local full backend shard run on the final executable revision. S01 and S02 each retain PASS WITH VERIFICATION LIMITS, including the legacy compatibility review. The bounded harness re-review in §12.13 also retains PASS WITH VERIFICATION LIMITS. Opening the draft requires neither another local full run nor another harness redesign.

1. Retain the independent slice reviews and confirmed corrections. Before merge, the following integration cases must pass on the PR head: D1–D21 (including D11b and D16b), G1–G4 (including G1-control), E1–E37, and [S02's F1–F38, H1–H26 and W1–W4](p15-c11-s02-control-changes-plan.md#6-acceptance-cases).
2. Obtain complete passing CI on the final C11 PR head before merge. Record the PR head SHA, run ID, all job outcomes and the synthetic merge SHA if CI checks out one. The [CI workflow](../../.github/workflows/ci.yml) runs the backend suite across eight shards, Ruff format and lint, mypy, migrations including Alembic drift, and the portal, Foundry and Compose jobs. Exact-head CI is outstanding.
3. Cover the C11 checks outside that workflow separately. It has no explicit `uv lock --check`, documentation checker or PR-range `git diff --check` step. Cite the recorded lock check for the unchanged dependency inputs (§12.12.5) or run it if those inputs change. Run `uv run python scripts/check_documentation.py` and `git diff --check origin/main...HEAD` for the PR documentation and diff. The reviewed compatibility checks and material mutation probes retain their recorded scope. Reassess affected evidence if the executable inputs change.

### 12.3 Separate events (after the merge; not merge gates)

[actor-b](work-register.md#actor-b) (needs C12 and C20 too), [profile-authority](work-register.md#profile-authority), consumers using B's scope, browser and AX work for any later UI, `p15-integration` and `p15-owner`. None is granted by this plan.

### 12.4 Integration evidence and the E4 gate-timeout investigation (Opus, 2026-11-30)

Sections 12.4–12.13 are dated evidence. References there to a required local full run describe the gate in force at the time. The [amended §12.2](#122-c11-checkpoint-merge-requirements) governs the draft and merge.

This section records the C11 integration verification and the investigation of its repeated full-run failure. It grants nothing: §12.2 still requires independent review of this correction and CI on the exact PR head. The full-run evidence below is kept run by run; isolated passes never stand in for a full run.

**Executable-code provenance (corrected).** An earlier unrecorded integration note said every commit after `38863655` was documentation. That is wrong: `beb0ff9` (S02-R3) changed executable tests. The accurate history:

| Commit | Production code | Executable test code | Documentation |
|---|---|---|---|
| `38863655766a6bcfd99b3a5e29c0eddb9b08f843` (S02-R2) | last change | changed | changed |
| `beb0ff965d73b6a61ed2b4f73fc554d86d706d84` (S02-R3) | unchanged | changed (UniqueWait evidence) | changed |
| `8875356fdb1142636c7b5f10938e159d51f8511d`, `7da1a753ed211728a05b5a02998dc38359b60e68` | unchanged | unchanged | records only |
| `7fdd656df646d81a6991fac0ba57a18b36785b4c` (this correction) | unchanged | changed (race harness and its tests) | `DEVELOPMENT.md` |

The final executable code is `7fdd656`. Its production code is unchanged since `38863655`.

#### 12.4.1 Integration verification at `7da1a753` (2026-11-27, kept separate)

- *Focused database and scenario set:* 5,133 passed, 6 skipped, 0 failed (56m30s).
- *Unit, first invocation (incomplete run):* `uv run pytest tests/unit -q ... -x -q`. It stopped at its first failure, the known environmental `tests/unit/test_config.py::test_local_session_allowed_origins_defaults_to_dev_topology_outside_production`. Its executed and passed counts were not captured: `-q` was given twice and the output was cut with `tail`. It is an incomplete run, not a result for the suite.
- *Unit, complete invocation (separate):* 2,453 passed, 1 failed (the same environmental `test_config` case), 90.18s.
- *Full shards, run B:* see §12.4.2.
- *Isolated rerun after run B:* the target's 30 parametrizations passed (35.62s).
- *Static checks:* `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`, the documentation check and `git diff --check origin/main...HEAD` were clean.
- *Alembic:* `alembic check` on a fresh disposable database at head `151` exited 0.

#### 12.4.2 The two failed full runs (kept separate)

Both failed on the same case: `tests/database/test_r01_e4_reference_corpus.py::test_a_lapse_before_the_final_check_refuses_rolls_everything_back_and_a_retry_succeeds[grant-capability_removed_from_the_role-final]`, in shard 4, with the gate's message "the request never reached the gated statement".

| Run | Code | Result | Wait at the assertion | At the report's database capture |
|---|---|---|---|---|
| A `run-20261127-083939-7164` | `beb0ff9` | 11,673 passed, 6 skipped, 1 failed (32m25s) | not reached after 18.20s | the request's *pre-final* authority read (`now()`) running, transaction 0.03s old |
| B `run-20261127-140459-29584` | `7da1a753` | 11,673 passed, 6 skipped, 1 failed (30m15s) | not reached after 16.12s | the request idle in transaction after its grant INSERT, transaction 0.05s old |

After run A, the target alone (30 parametrizations) and the whole file (99) passed. Those reruns are recorded in S02 plan §11.5.

#### 12.4.3 Reconstruction: "not reached" and "reached/fired" in one report

Neither report is internally inconsistent. The sections are taken at different instants, in this order:
1. The assertion's own `describe()` is evaluated at the deadline.
2. `activity_report` uses the request's pool.
3. The report headline's second `describe()` is evaluated.
4. The report then reads the database section, the gate section, the pool and the stacks, each live at its own instant.

In run B the monotonic event tail shows the sequence. The previous request finished 16.34s before the capture, and the gate was armed then. The request thread started at −16.28s and made **no pool checkout for 16s**, although the pool's only connection was idle in the pool. At −0.21s `activity_report` checked that connection out and back in. The request then checked it out at −0.06s and ran its pre-final read and its INSERT, and its final authority statement matched the gate at −0.03s.

So the headline ("not reached after 16.28s", at about −0.06s) and the gate section ("reached=True fired=True", later) describe one gate and one attempt at two instants. The request resumed during the capture. Run A is the same, with the capture taken 0.03s into the pre-final read.

The gate itself was verified: it matched only the request's final `clock_timestamp()` authority statement, after the INSERT, and never the earlier `now()` read. The request was never waiting on SQL, a lock or the pool: no non-idle backend, deadlock counter 0, and a QueuePool with a queued connection does not wait. It was not executing SQL at the deadline. Earlier deadline reports show the same signature *before* C11:
- this test on 2026-11-21 (`[revoke-campaign_archived-final]`, shard 1, 16.08s) and 2026-11-24 (`[revoke-membership_ended-final]`, shard 4, 16.62s);
- other R01 race tests (S4b routes, S5-D invitations).

#### 12.4.4 Discriminating experiments (temporary instrumentation, exact bytes restored)

A temporary probe (`tests/_stall_probe.py` plus a two-line hook in `StatementGate.wait_reached`, removed afterwards; restored hashes compared) sampled every thread's stack every 0.1s on its own thread, with monotonic timestamps. During each gate wait it armed `faulthandler`, which dumps from a C thread without the GIL. It later also timed every garbage collection through `gc.callbacks`. One side effect: while armed, it replaced pytest's `faulthandler_timeout` timer.

- **Probe run 1** (`7da1a753`, `run-20261130-121342-1172`): **passed**, 11,674 passed, 6 skipped (33m38s). No target failure. One near-miss gate waited **13.73s** (S02 `test_f24`):
  - the sampler itself could not run from +0.13s to +13.68s;
  - four `faulthandler` dumps, 3s apart, show the TestClient event-loop thread on one line, `pydantic/_internal/_config.py:93`, inside FastAPI's per-app route-state build, with every other thread waiting for the GIL;
  - the process was not suspended, because the C watchdog fired on time.
- **Probe run 2** (`7da1a753`, plus GC timing, `run-20261130-124830-820`): **failed**, 11,673 passed, 6 skipped, 1 failed (32m18s). The failure was a different R01 race test, `test_r01_s5e2_membership_routes.py::test_a_role_that_lapses_before_the_final_statement_...[unkeyed-change]`: gate "not reached after 17.77s".
  - The gate was armed at monotonic 479976.44 and the wait ended at 479993.59.
  - A **generation-2 collection of 17.087s** on the event-loop thread, freeing 11,447,164 objects, fills that interval.
  - The shard processes logged gen-2 collections of up to 18.57s (shard 2), 21.05s (shard 3) and 18.75s (shard 4), with up to 19.4 million live objects.
- **`origin/main` (`ebe6c72`) with the identical probe** (worktree on Python 3.13.12, the same pydantic and FastAPI): 11,358 passed, 6 skipped, 1 failed.
  - The failure is a **probe artifact**. The probe was first imported inside `test_deadline_diagnostics.py`, which points the report directory at its `tmp_path`, so the probe's extra file broke that test's "one report" assertion. The same artifact put shard 2's GC log in that directory.
  - Gen-2 collections reached 11.99s (shard 1), 17.98s (shard 3) and 13.26s (shard 4, the E4 shard).
  - The mechanism therefore exists without C11. One run per side does not establish a difference in frequency.
- **Per-call garbage** (no database; `create_app()`, TestClient start/stop and one request, five repeats each): HEAD builds 72,757 objects and leaves 70,576 as cyclic garbage; `origin/main` builds 71,225 and leaves 69,090. C11's two routers add 1,532 objects per call (+2.15%). C11's new test files also shifted the round-robin shard assignment of later files. Neither is shown to cause the failure; both are recorded as contributions of unknown size.

#### 12.4.5 Established cause

A long-lived shard process accumulates generation-2 cyclic garbage, most of it from race tests that build a fresh FastAPI application and TestClient for every call. A full collection holds the GIL for its whole run, and runs reached 12–21s under four-shard load. While it runs no thread of the process makes progress: not the request, not the event loop, not the test thread. When such a pause lands inside a gate's 15s wall-clock reach wait, the wait expires although the request is not stuck. The test thread itself wakes only when the collection ends (16.12s and 18.20s in runs A and B), and the request resumes at the same moment, which is why it appeared to be released by the report's own pool use.

This is a **test-harness defect**: the deadline is charged for interpreter-wide pauses. It is not a production or authorization defect. C11's final authority statement was matched correctly and never stalled.

#### 12.4.6 Correction (`7fdd656`)

- **`tests/deadline_diagnostics.py`:**
  - a `gc.callbacks` meter, `gc_paused_seconds()`. It counts a collection whose stop callback has not yet run, because the waiting thread can take the GIL between the end of the collection and that Python callback (found by the new unit test). The total and the in-progress start are kept as one atomically replaced pair.
  - a report section listing long collections (first section);
  - a capture-instant note on the gate section.
- **`tests/http_race_support.py`:** `wait_for_event`. `StatementGate.wait_reached` (and `NthGate`) allows `WAIT_SECONDS` (15s) of time in which the process could run. Only measured collection time is excluded, and the wait never exceeds 4 budgets (60s) of wall time. The assertion message states the excluded time.
- **Unchanged:** gate placement and patterns, the lapse point (`during()` after the gate is reached), the refusal, rollback and disclosure assertions, the retry, and the hold and other waits.
- **`docs/DEVELOPMENT.md`:** the report and deadline semantics.

#### 12.4.7 Verification of the correction

- **Same discriminating condition, old against new** (direct pytest, not the runner). A temporary plugin set the gate budget to 0.6s, prepared 25 million cyclic objects before the gate was armed, and made the request's first pool checkout run one real full collection inside the gate wait.

  | Attempt | Induced pause | Baseline harness (`7da1a753`) | Corrected harness |
  |---|---|---|---|
  | First attempt, not discriminating | 0.66–0.69s, against a 1.0s budget | passed | passed |
  | Calibration | 2.385s, with 40 million objects | — | passed |
  | Rounds 1 and 2 | 1.31–1.35s | **failed**: "never reached" | **passed** |
  | Final bytes | 1.79s (baseline), 1.97s (corrected) | **failed** | **passed** |

- **Authorization protection control.** With `AuthorizationPlan.finalize`'s `raise requirement.refusal()` replaced by `pass`, the target fails `201 == 403`, both without and with the induced pause. The corrected wait still gates the final statement and the assertions still bite. Restored, hash equal.
- **Harness mutations** (restored, hashes equal):
  - *HM1*, the wait counts pauses: the unit tests (2 failed) and the target under the induced pause (failed) both catch it.
  - *HM2*, the meter omits the in-progress collection: the unit tests (1 failed) and the target under the induced pause (failed) both catch it.
- **New unit tests** (`tests/unit/test_gate_wait_collection_pause.py`). A real collection runs inside the wait, started only once the waiter is observed blocked in that event's own `Condition.wait`. The precondition window is checked: a pause outside it fails as inconclusive, never passes. The ceiling is still enforced. Results on the final bytes: alone, 3 of 3 runs passed; inside the full unit suite, 4 of 4 runs gave 2,458 passed and 1 failed (the environmental `test_config` case).
- **Errors in my own draft, caught by the new test and corrected before commit:**
  - the collector first mistook `Thread.start`'s internal wait for the gate wait;
  - the meter missed a collection whose stop callback had not run;
  - garbage calibration on a single sample under-sized the pause, and sizing at 6× the budget overran the ceiling;
  - each produced a failing or inconclusive run, not a false pass.
- **Focused runs** on the final harness bytes:
  - target: 1 passed;
  - all 30 parametrizations: 30 passed (36.94s);
  - whole file: 99 passed (1m43s);
  - gate and helper group (both diagnostics test files, the new unit file, `test_r01_s5e2_lock_order.py`, `test_authorization_plan_guard.py`): 112 passed, after the unit-test fixes. Earlier runs of that group with the draft unit test showed 1 failed, the draft's own error above.
- **Shard 4 alone** (a scratch driver using the runner's own partition, cluster and isolation functions; E4 is in shard 4 in every tree compared):
  - corrected code: 3,227 passed (23m57s);
  - `origin/main`: 3,369 passed (21m02s).
- **Final full backend run on `7fdd656`**, alone on the machine (`run-20261130-151918-19908`): **11,679 passed, 6 skipped, 0 failed**, 11,685 collected and executed, 31m15s, no deadline reports.
- **Static checks:** `ruff format --check` (1,016 files), `ruff check`, `mypy src` (307 files), `uv lock --check`, `scripts/check_documentation.py` and `git diff --check` were clean.
- **Alembic:** `alembic upgrade head` then `alembic check` on a fresh disposable database exited 0 at single head `151_assign_control_delegations`, and the database was dropped. The configured database was not touched.

Evidence (gitignored, local): `.tmp/c11-e4-investigation/`. It holds both failed runs' shard-4 logs and reports with `SHA256SUMS.txt`, the earlier reports, the finalization session's outputs, both probe runs, the `origin/main` probe run, the shard-4 run and the final run.

#### 12.4.8 Limits

- **The pauses remain.** Long collections still occur. Only the gate-reach deadline stops charging for them. The gate's hold (15s), `Request.wait`, the blocked-session waits, `gated()`'s 30s completion wait and module patience timers still use wall time and can fail the same way. No failure there is established, so they are unchanged.
- **The ceiling.** A total pause beyond about 45s inside one gate wait, or repeated pauses beyond the 60s ceiling, still fail.
- **C11's share is not quantified.** Its contribution (+2.15% garbage per call, and the shard reshuffle) is measured but its effect on failure frequency is not; one run per side cannot establish one.
- **What one passing run shows.** The final full run had no gate failure. That shows the corrected suite can pass; it does not prove such a pause never recurs or was exercised in that run.
- **Probe artifacts.** The probe replaced pytest's 600s `faulthandler` timer while armed. Its file broke one diagnostics test on `origin/main`, and that run is not counted as a failure of `origin/main`.
- **Unit-test dependence on calibration.** The unit test relies on calibrated garbage sizes; outside its window it fails as inconclusive.
- **Not done.** Independent review of this correction, exact-head CI and the checkpoint PR are outstanding. No PR, merge, consumers, browser or AX checks, pilots or acceptance; §12.2 is not waived.

### 12.5 Independent E4 harness review (Codex, 2026-11-30)

**Disposition.** Harness correction at `7fdd656` — **CHANGES REQUIRED**. Authorization discrimination — **PASS**. Investigation — **PASS WITH ATTRIBUTION LIMITS** as qualified below. The four-shard run **satisfies §12.2's full-backend run requirement for the executable code at `7fdd656`**. A later executable correction comes under the same final-code requirement. S01 and S02 carry forward **PASS WITH VERIFICATION LIMITS**. Exact-head CI remains outstanding.

At review start, `phase15/completion` was clean and matched its local upstream ref at `99a94b93ebb845521b54f071b31446114b79385f`. Its direct parent is `7fdd656df646d81a6991fac0ba57a18b36785b4c`, whose direct parent is `7da1a753ed211728a05b5a02998dc38359b60e68`. The correction touched the two test helpers, three test files and DEVELOPMENT.md. The following commit touched only this plan and the register. The `src/` tree matches `38863655`.

#### Harness findings

1. **The deadline can accept a late gate (Medium).** In `tests/http_race_support.py:53`, the expired branch reads the event's *current* state. The success branch at line 54 also lacks a reach-time check. Under the actual 15 s budget and 60 s ceiling, a real cyclic finalizer released the GIL for most of the interval, then held it across the ceiling and set a real event at **60.419 s**. The helper returned **true** at 60.419 s. A separate zero-GC control held the GIL across a 40 ms budget and set the event at 111 ms. That also returned true, with zero seconds excluded. A suspended Python waiter may resume late. The defect is accepting a gate first reached after expiry.
2. **The two clocks do not describe a single observation (Medium).** Both clocks use `time.monotonic()`, but `wait_for_event` samples wall time and cumulative GC separately at entry and in its loop (lines 45–51). Line-trace probes forced a real collection between those reads. At entry, 107 ms of overlap was entirely charged to a 60 ms budget, producing an early refusal with zero exclusion. At observation, an unset event with a 200 ms ceiling resumed after 243 ms, then waited **another 204 ms** because the timeout used the old wall timestamp. Separately, a reader of `tests/deadline_diagnostics.py:98–99` observed an active tuple, resumed after the stop callback, and included 80 ms after collection. Its next cumulative reading went *backwards* by 80 ms. Atomic tuple replacement protects the fields from tearing. It does not synchronize them with the clock read.
3. **The measured interval can include runnable application time (Medium).** On the review runtime (GIL-enabled CPython 3.13.12), a real cycle's finalizer waited on a threading event. Two other Python waiters started at different times during that same collection. The main thread set their event while the collector remained blocked. Both 50 ms waits passed at 127 and 86 ms, crediting essentially their whole waits as GC. This is a counterexample to the process-freeze claims in DEVELOPMENT.md, the diagnostic report and §12.4.5. A second probe blocked a later GC start callback. The 40 ms wait passed after 90 ms, before that callback even allowed the collection body to start. It is evidence of an active collection, insufficient by itself to establish that the request could make no progress.
4. **The new unit helper leaks state on exceptional paths (Low).** `tests/unit/test_gate_wait_collection_pause.py:45,94–96` unconditionally enables cyclic GC and joins the collector only following a normal wait return. Starting with GC disabled reproduced the state change. Injecting an exception from the supplied wait propagated the original exception but left a live collector polling until its 10 s assertion fired in the background. The production-independent gate listener's release, bounded cleanup, eventual removal and exception preservation passed their existing tests.

**Cases that held.** Small controlled schedules gave the expected exclusions for a completed collection before entry (0 s), a collection straddling entry (only 5 s of overlap), and a collection ending exactly at the 15 s nominal deadline (13 s credited). With coherent sampling and an unset event, the modeled wait expired at 60 s both during collection and at its stop. A real unset wait also timed out while a finalizer remained active. On this CPython build recursive and competing `gc.collect()` calls both returned zero during a collection, and an observer saw one start/stop pair. Staggered waits use independent baselines, each with its own overlap. Repeated normal installation left one process-lifetime callback, and waits and exceptions added none. An ordinary delayed event failed at its budget, as did the database test's deliberately stuck request. These controls do not exercise the failing interleavings above. The real-GC unit tests widen the ceiling to 20 budgets for their calibrated old/new comparison. Their separate ceiling case uses an unset event and a simulated continuously advancing meter. An initial scaled late-set probe read its timestamp before the setter finished and was inconclusive. Synchronizing the timestamp read showed that either thread could resume first. A controlled GIL handoff reproduced the late pass twice at a 160 ms ceiling and once at the default 60 s ceiling.

#### Cause and strength of the evidence

- **Original full runs.** All six hashes in the investigation manifest matched. A (`beb0ff9`) and B (`7da1a753`) each had 11,673 passed, 6 skipped and the same single E4 final-grant failure. A's assertion was at 18.20 s. Its request was in the pre-final `now()` read at DB capture, and the subsequent gate snapshot was **still false**, seen 0/1 at 18.34 s. B's assertion was at 16.12 s and its report headline at 16.28 s. The later DB snapshot saw the INSERT completed, followed by a gate snapshot with the final `clock_timestamp()` match, fired 1/1 at capture. The assertion description, pool activity query, headline, direct DB query, gate and stacks are sequential live reads. This explains B without a second attempt. The checkout and SQL tails show late request progress and supply no positive evidence of lock or pool exhaustion. Neither report timed collections. GC is a plausible explanation for each, with individual attribution unresolved. Separately, after A the 30 parameters and 99-test file passed, and after B the 30 parameters passed.
- **Probed runs.** Probe 1 passed 11,674 with 6 skipped. Its 13.730 s F24 near miss has a sampler gap of +0.13 to +13.68 s and four watchdog dumps on the same Pydantic frame. Timing a GC was outside that probe. Probe 2 failed a different S5-E2 test, with 11,673 passed and 6 skipped. Its 17.154 s arm-to-end interval coincided with a 17.087 s generation-2 collection on the event loop freeing 11,447,164 objects. That strongly supports GC-induced delay in that failure. The sampler recorded a sample at +8.205 s. The GC CSV records its timestamp *after* enumerating objects, so it cannot establish exact interval endpoints or continuous process-wide suspension. The induced target experiments establish the causal mechanism directly.
- **Pre-C11 and main.** The November 21 and 24 E4 reports establish earlier timeouts on other parameters. The instrumented `ebe6c72` main run recorded gen-2 intervals up to 11.988, 17.983 and 13.263 s on shards 1, 3 and 4. Of 11,365 executed, 11,358 passed, 6 skipped and the single diagnostics failure came from the probe's extra `stall-19924-001.txt` raising its file count to two. Shard 2's detailed GC trace was in temporary storage and is absent. The probe also displaced pytest's watchdog while armed. Separately, corrected shard 4 alone passed 3,227 and main shard 4 alone passed 3,369. For the main standalone run the archive contains the driver summary in `scratch-outputs/single4-main.out`. Its detailed pytest and PostgreSQL logs are missing. These runs establish pre-existing susceptibility. They cannot quantify comparative frequency or C11's causal share. The small per-app experiment and changed partition are possible contributors, with no attribution to either historical failure.

#### Authorization discrimination and integration evidence

The target uses the inherited reach wait on `NthGate`. Its final pattern matches `clock_timestamp()` after the grant INSERT. The test checks the match, commits the capability change externally, releases the request, checks the HTTP refusal and durable snapshot, checks advisory lock cleanup, undoes the change and verifies a successful retry. The query parameters also check disclosure. These paths and the production authorization code are byte-identical across the correction.

The retained induced-pause series separates the first inconclusive 0.656/0.687 s controls (both inside 1 s), the corrected-only 2.385 s calibration and the three above-budget old/new pairs in §12.4.7. The scratch logs preserve durations and worker identity. The retained plugin prepares the cycles after the gate listener is installed and before the request starts, then collects on the request worker's first checkout. Gate age therefore includes preparation time. Only the separate unit probe explicitly waits until the waiter is blocked on this event's condition. The original refusal and harness-mutation outcomes are recorded in §12.4.7 without full per-invocation pytest transcripts in that archive.

Independent pytest runs on a disposable PostgreSQL 18 cluster passed the exact target (1), its parameter group (30) and the helper/structural group (169). The last group covered the new pause tests, both diagnostics files, statement-gate teardown, S5-E2 lock order, the authorization plan guard, and E4, C11 and shared R01 structural tests. Review controls used process-local method replacements and the retained checkout plugin (25 million cycles, 0.6 s gate budget).

| Control | Observed outcome |
|---|---|
| Baseline reach method from `7da1a753` vs. corrected method | Baseline timed out with a 1.493 s collection. Correction passed with 1.486 s. A separate baseline run confirmed the “never reached” assertion at 1.502 s of collection. |
| Final refusal disabled | The target failed with HTTP 201 against expected 403 both without a pause and with a 1.480 s collection. |
| HM1, force the wait's exclusion to zero | Induced target failed at the gate (1.422 s collection). The unit file had 2 failures and 3 passes. |
| HM2, omit the collection in progress | Induced target failed at the gate (1.411 s collection). The unit file had 1 failure and 4 passes. |

The probes used temporary processes, plugins and clusters. The harness, meter, pause tests, target and authorization module matched the exact Git checkout bytes after verification.

**Full-run verdict.** The retained final runner summary and all four pytest logs agree for `run-20261130-151918-19908`. Its disjoint partition covered 502 files and all 11,685 collected cases. All four shards exited zero, with **11,679 passed and 6 skipped** in 31m15s and no deadline reports. The investigation identifies `7fdd656` as the executable revision, consistent with the commit/run chronology and records-only child. The logs verify the counts and partition. They contain no per-gate trace establishing that a long collection occurred during E4 on that run. The review used this recorded full run without repeating shards.

**Scope of the remaining risk.** Gate holds (including `NthGate`'s own patience), request completion, blocked-session waits, the E4 helper's 30 s completion wait and module patience timers still charge wall time. They can expire under a long collection. Neither §12.2 nor DEVELOPMENT.md requires conversion of all waits. This is an existing limitation. The open findings concern promises made for the corrected reach wait itself and cleanup in its new unit helper.

### 12.6 Correction of the E4 harness review findings (Opus, 2026-11-30)

**Status.** Harness findings 1–4 of §12.5 are **corrected, pending independent confirmation**. §12.5's findings, dispositions and attribution limits stand unchanged as history. S01 and S02 keep **PASS WITH VERIFICATION LIMITS**. No production code changed: `src/` is identical to `38863655`.

**Baseline and commits.** HEAD equalled origin at `99a94b93ebb845521b54f071b31446114b79385f` with Luna's uncommitted review edits present; those were committed verbatim first.

| Commit | Content |
|---|---|
| `0082c6c72ad485cd66489bdce72c3a7871c1b7d5` | Luna's §12.5 and register edits, byte-identical to the worktree copies |
| `21a03822664467782484cec499f8a6bab0fad610` | First redesign: timestamped arrival verdict; settling on gate entry (superseded, see below) |
| `9e8f783f2e524f2b04e1a3756fc895757e5a3f5b` | Settling moved before the test starts (conftest setup hook) |
| `438103f4caaca770ca00a4de7cb89a148c561cce` | Tooling: the local shard runner defaults to CI's eight shards (owner request; separate from the correction) |
| `4423d3f670102bc01d32991b5d1cb67dc95baa6a` | Settling freezes its survivors (cost) — **final executable code** |

Review range: `99a94b93..` this records commit; the correction alone is `0082c6c7..4423d3f6` (minus the tooling commit `438103f4`). Before anything was pushed, a staged deletion of the old unit file slipped into my first commit of Luna's review; both unpushed commits were rebuilt so that `0082c6c7` holds only her two files.

#### 12.6.1 The four findings reproduced before any change (at `99a94b93`)

A controlled script (no repository change) ran each case against the reviewed harness:

| Finding | Reproduction | Observed |
|---|---|---|
| 1 | Zero-GC late arrival: a thread kept the GIL past a 0.05 s deadline (switch interval 5 s), then set the event | `wait_for_event` returned **true** at 0.100 s; GC 0.000 s |
| 2 | A reader held an active meter tuple, resumed 80 ms after the collection's stop callback | cumulative reading went **backwards**, 0.139 s then 0.058 s |
| 2 | A real collection forced between the entry clock read and the baseline meter read | early refusal at 0.119 s with **0 s excluded** (budget 0.06 s) |
| 3 | A collection held by a finalizer blocked on an event; another thread ran and set the awaited event at about 0.12 s | **true** at 0.123 s with 0.123 s credited as GC (budget 0.05 s) |
| 4 | Unit helper with GC initially disabled; then a wait that raises | GC left **enabled**; one **live collector thread** after the exception |

#### 12.6.2 Reassessment and design

Subtracting callback intervals cannot be made sound: an interval between a collection's start and stop callbacks can include runnable time (finding 3), and any credit therefore rewards it. The pause-credit wait was removed, not patched. The design keeps two times apart and moves collection debt out of the race:

- **Arrival deadline (the verdict).** `Arrival` records the arrival time and sets the event under one lock; `at()` reads under the same lock. `await_arrival` judges the arrival by that timestamp against a plain monotonic deadline, `armed_at + WAIT_SECONDS`: on time exactly when marked at or before it. A gate first reached after the deadline fails even if the observer finds the event set when it wakes; a gate reached before passes even if the observer wakes late. There is no ceiling and no GC credit.
- **Observation time (reporting only).** When the waiting thread can look is reported (`observed at +…s`) and never used in the verdict. Nothing in the harness can bound it: a thread that cannot run observes late.
- **Subclasses.** `NthGate`, `HoldAllGate` and the S5-E5 cycle gate signal through `_signal_reached`; an event set without its arrival time is never on time.
- **Collection debt settled before the test.** A `tryfirst` `pytest_runtest_setup` hook in `tests/conftest.py` runs one full collection before the fixtures and body of each of the 2,515 tests (of 11,700; 59 files) whose module uses the race harness, directly or through another test module (every one of the 49 gate-using files is selected). Each settle ends with `gc.freeze()`, so later collections walk only newer objects; every 50th settle unfreezes first and collects everything, still before the test. Reference counting is unaffected; only cyclic garbage formed from frozen objects waits for a full settle.
- **Diagnostics only.** The meter keeps a monotonic completed-collection total and reports a collection in progress separately, with the frozen count. Its text calls an interval evidence of an active collection, not proof of suspension.

**How the design was reached (each step kept as evidence).**
1. `21a03822` settled on `StatementGate.__enter__`. Its full four-shard run **failed 3 tests** (11,691 passed, 6 skipped, 46m; `run-20261130-171855-33272`): a recipient role created to expire 2 s later lapsed during a settle of over 2 s, before its race (`200` instead of `409`, `test_a_recipient_assignment_that_lapses_while_the_transfer_waits_is_refused_unchanged`); and two timing assertions measured from before the gate (`test_the_cleanup_wait_is_bounded_in_total_across_workers`, about 2.9 s of settle; `test_a_gate_that_is_never_reached_…`, "the deadline moved: 15.3 s", about 12 s of settle). Settling inside a test moves time-based setup relative to the race, which this correction must not do.
2. `9e8f783f` settled in the setup hook instead. Its full four-shard run **passed**, 11,696 passed, 6 skipped, in **1h18m24s** (`run-20261130-181924-25588`): one unfrozen full collection before each race test walked millions of long-lived objects.
3. `4423d3f6` freezes the survivors: a synthetic five-million-object heap collected in 0.002 s instead of 0.161 s.

#### 12.6.3 Regressions (`tests/unit/test_gate_arrival_deadline.py`, replaces `test_gate_wait_collection_pause.py`)

Finding 1: late arrival with zero GC fails although the waiter then sees the event set; a pre-deadline arrival passes although the waiter looks late; boundaries — an arrival at −1 µs and exactly at the deadline is on time, +1 µs and +5 s is not (no second bound); a gate never reached fails at its deadline; `StatementGate.wait_reached` fails a late arrival ("reached LATE"). Finding 2: the marker is inside `mark` when the deadline passes and the observer still judges by the recorded pre-deadline time; completed collection time never goes backwards and a running collection is reported apart. Finding 3: a collection whose finalizer lets other threads run, crossing the wait's entry (still active at the verdict, late arrival judged after the mark) earns no credit; an arrival during a collection before the deadline is on time; a collection crossing the deadline earns no credit; a gate reached on time passes although such a collection spans its entry, arming, arrival and deadline. Settling: the setup hook settled this very test; settling collects accumulated garbage and keeps the GC setting (initially disabled and enabled); survivors are frozen and a periodic full settle reclaims frozen cycles; only modules that use the harness, directly or indirectly, are settled. Finding 4: the controlled-collection helper restores the prior GC setting (disabled and enabled) and, when its body raises, ends its collector and restores state.

#### 12.6.4 The induced-pause authorization experiment, against the revised design

Same target, plugin and condition as §12.4.7 (25 million cycles, 0.6 s gate budget, one forced full collection at the request worker's first checkout after the gate is armed), with three garbage placements and each harness version's files swapped in and restored by hash. Accumulated debt from earlier tests is the real scenario; garbage created inside the test is a collection the test itself triggers.

| Harness | Debt before the test | Garbage in the test body, before the gate | Garbage inside the race |
|---|---|---|---|
| Baseline `7da1a753` | fails "never reached" (1.68 s collection) | fails (1.67 s) | fails (1.63 s) |
| Pause credit `7fdd656` | passes (1.61 s, credited) | passes (1.66 s, credited) | passes (1.65 s, credited) |
| Revised (`9e8f783f` bytes) | **passes**: settled at setup; in-race collection 0.174 s | **fails**: late arrival | **fails**: late arrival |
| Revised (`4423d3f6`, freezing) | **passes**: in-race collection 0.017 s | **fails**: late arrival | **fails**: late arrival |

The revised failures are the required semantics: a gate first reached after its deadline fails. An earlier version of the "debt before the test" placement fired its collection at the test's preparation request, before any gate existed, and so did not discriminate; it is not counted, and the trigger now waits for a checkout after arming.

**Mutation controls on the final bytes** (each restored byte-for-byte, hash compared): production final-check refusal disabled — the target fails `201`≠`403` without a pause and with induced debt; M1 verdict from the event sampled after waking — 5 unit failures; M2 arrival read without its lock — 1; M3 credit for an active collection — 1 (an earlier, weaker crossing-entry case let M3 survive; the case was strengthened); M4 no settling before a race test — 1 unit failure and the induced-debt target fails; M5 meter counts the collection in progress — 1; M6 helper does not restore the GC setting — 2; M7 settle does not freeze — 1. Unmutated: 23 unit passed, target passed with and without induced debt.

#### 12.6.5 Verification

- Unit suite on the final bytes: 2,476 passed, 1 failed (the environmental `test_config` case); the arrival/diagnostics/hold unit files 37 passed twice.
- Database on the final bytes: the transfer lapse test, both diagnostics files, the whole E4 file and the S5-E2 lock-order file, 168 passed in one process.
- On the working bytes just before `21a03822` (kept separate): target 1, its 30 parameters, whole file 99 passed; the 49 gate-using files plus structural tests 2,364 passed, 6 skipped, 1 failed — my crossing-collection unit case, whose collection started after a 0.05 s deadline in a large process; it was reordered before that commit. These files were not rerun as one set on the final bytes; the final full run covers them.
- **Final full backend run on `4423d3f6`** (eight shards, alone on the machine, `run-20261130-194556-20104`): **11,697 passed, 6 skipped, 0 failed**, 11,703 collected and executed, 19m31s.
- Static: `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`, the documentation check and `git diff --check` clean. Migrations are unchanged since §12.4's Alembic check.
- Full runs kept separate: `7fdd656` (§12.4, 11,679 passed, accepted in §12.5 as that revision's full run); `21a03822` failed (3); `9e8f783f` passed (1h18m); `4423d3f6` passed (final).

#### 12.6.6 Causal conclusions (bounded)

- GC-induced gate timeouts were reproduced (§12.4.4 probe run 2; the induced experiments).
- Neither original E4 failure (runs A and B) recorded GC timing; GC remains a plausible, unproven explanation for each.
- Runs A and B have different diagnostic evidence (§12.5): A's gate snapshot was still unreached; B's had fired during capture.
- No frequency comparison and no production or C11 defect was established.
- §12.4.5's and the earlier DEVELOPMENT.md wording that no thread makes progress during a collection is overstated (finding 3); DEVELOPMENT.md and the diagnostics now say evidence of an active collection.

#### 12.6.7 Limits

- Settling does not bound a collection the test itself triggers; such a collection inside a race still fails the gate, by design.
- The gate's hold, `NthGate` patience, `Request.wait`, direct waits on `gate.reached`, blocked-session waits and `gated()`'s 30 s completion wait still use wall time.
- Observation time is unbounded; only arrival is judged.
- Freezing keeps cyclic garbage formed from frozen objects for up to 50 race tests; memory was not separately measured.
- The setup hook selects by module dependency; a future gate user reached only through a non-`tests` helper would not be settled (its gate is still judged correctly).
- Settling costs time: the final eight-shard run took 19m31s; no eight-shard run without settling was made for comparison.
- Not done: independent confirmation of this correction, exact-head CI and the checkpoint PR. No PR, CI-gate waiver, consumers, browser or AX checks, pilots or acceptance.

Evidence (gitignored): `.tmp/c11-e4-investigation/review-correction-20261130/` — reproduction script and output, matrix and mutation scripts and outputs, the plugin, the three full runs and edit scripts.

### 12.7 Independent re-review of the E4 redesign (Codex, 2026-11-30)

**Disposition.** The original late-arrival, split-clock and runnable-time-credit defects are corrected. The original raising-body cleanup case is also corrected, with a remaining collector-start failure under finding 4. The final harness and process-wide freezing design require changes. The eight-shard runner passes the assignment and execution checks, with a documentation correction outstanding. The final full run satisfies §12.2's full-backend run requirement on `4423d3f6`. S01 and S02 carry forward **PASS WITH VERIFICATION LIMITS**. Exact-head CI remains outstanding.

**Provenance.** The starting worktree was clean on `phase15/completion`, with HEAD and its local upstream ref at `b10749beb74580c166264443d862698571b3502c`. Verified baseline `99a94b93ebb845521b54f071b31446114b79385f` and each full SHA in §12.6 against Git. The direct-parent chain is `99a94b93 → 0082c6c7 → 21a03822 → 9e8f783f → 438103f4 → 4423d3f6 → b10749be`. The first and last children in that range contain review records only. The harness changes affect test support, its callers, tests and DEVELOPMENT.md. The separate tooling commit changes the runner default, CLAUDE.md and DEVELOPMENT.md. The production tree matches `38863655`.

#### Original findings and the final arrival verdict

| §12.5 finding | Independent result on the final code |
|---|---|
| 1. Late gate accepted | **Closed.** The first mark at or before `armed_at + WAIT_SECONDS` passes, including exact equality and delayed observation. A late mark fails, including when the event is already set. The old secondary ceiling and pause-credit loop are gone. |
| 2. Split wall/GC observations | **Closed for the reported accounting defect.** One monotonic arrival timestamp decides the verdict. The completed-collection total and active start are diagnostics only. The normal-path lock lets a pre-deadline marker finish publishing before the observer reads. The interrupted-publication case below is separate. |
| 3. Runnable time credited as GC | **Closed.** The regression keeps a real finalizer active across wait entry and the late mark. Other threads run, but the verdict grants zero GC credit. The strengthened case kills M3. |
| 4. Collector and GC-setting cleanup | **Original case reproduced as corrected. Exception handling still requires changes.** Normal completion and a raising body release and join a started collector and preserve the incoming GC setting. If thread creation fails, cleanup joins an unstarted collector before it restores GC. |

**Interrupted publication (Medium).** In `tests/http_race_support.py:129`, `mark()` assigns `_at` before calling `event.set()`. A controlled cancellation at entry to the real event's `set()` unwound the lock. The event remained unset, the waiter returned **true** at expiry, and retrying `mark()` left the event unset. The unit case that sets an event without a timestamp exercises the reverse ordering. A clock exception before assignment correctly left the gate unmarked. This probe forced the interruption in the synchronous marker. The HTTP controls showed no such production failure.

**Wait termination.** The event wait uses the remaining wall budget. A missing request or an event signalled without a mark fails, and the usual request and listener teardown still pass. After that timed wait, `arrival.at()` takes the marker's lock without a timeout. Parking a marker inside its clock held a live observer in `at()` 270 ms past a 40 ms deadline, until the marker was released. Normal markers use the monotonic clock and a short event notification. A stalled publisher adds an unbounded lock dependency even when the observing thread can run. Observation and later live report sections retain their own times.

**Collector startup (Low).** Forcing `Thread.start()` in `tests/unit/test_gate_arrival_deadline.py:81` to raise “can't start new thread” produced “cannot join thread before it is started” and left initially enabled automatic GC **disabled**. The probe restored the process setting. The failure occurs before the context manager yields, outside the raising-body regression.

#### Pre-test collection and freezing — changes required

The root `tryfirst` setup hook ran before pytest set up the current item's fixtures, including the first observed session fixture. A higher-scope fixture can already be live from a preceding item. The final code does no settling on gate entry. Fresh full collection of **11,703 unique node IDs in 502 files** selected **2,518 tests in 59 files**. The 2,515/11,700 count in §12.6 describes an earlier tree. An independent transitive import-graph check agreed with the runtime selector. Of the archived 49 caller-list files, 48 were selected. The exception, `tests/unit/test_deadline_diagnostics.py`, uses the report module only. The other 11 selected files share helpers or fixtures. For example, read-only reveal-delegation cases are settled because their fixtures come from race modules. Selection counts whole modules, including cases that never open a gate.

1. **The hook takes ownership of the entire frozen generation (Medium).** Settles 1, 51, 101 and so on unfreeze the whole interpreter, collect, then freeze every survivor. Intervening settles collect the ordinary generations and then freeze survivors. The called operations preserved the prior automatic-GC flag and callback list. The first sweep reclaimed a cyclic object that a caller had deliberately frozen before the harness ran. At the other end, there is no session unfreeze or final sweep. In separate passing and deliberately failing in-process pytest sessions, frozen count went from zero to **65,640**. A session-owned cyclic resource remained visible through its weakref after teardown and an explicit collection in the host. Unfreezing and collecting reclaimed it. A CLI shard exits and the OS reclaims its memory. Within a shard, unselected tests after the last selected item can still inherit the frozen heap.
2. **Freezing hides live tasks from the existing deadline report (Medium).** A real open event loop with a named pending task appeared in `deadline_diagnostics._tasks_section()` immediately before settling. The same loop and task disappeared from the report immediately afterward while the task was demonstrably still pending. The collector at `tests/deadline_diagnostics.py:214` enumerates `gc.get_objects()`, which omits frozen objects. This regresses the documented asyncio evidence even in a fresh one-shot worker.
3. **Reclamation depends on the next selected sweep.** A live `create_app()` instance frozen at setup survived dropping its last external reference and explicit GC. Its weakref cleared at settle 51. Across settles 2–50, a bounded fixture-like workload retained 49 cyclic 256 KiB payloads, delayed all 49 finalizers and increased traced Python allocation by **12.314 MiB**. At settle 51 all 49 finalizers ran and the delta fell to **0.042 MiB**. This measures deliberate survivor retention. It does not estimate shard peak RSS or imply that every app survives the pre-test collection. Fresh unreachable debt was reclaimed. The real connection-quarantine and request-cancellation tests passed. No masked authorization or fixture-cleanup defect in those tests was demonstrated.

#### Authorization, tooling and full-run evidence

**Focused verification.** On disposable PostgreSQL 18, the exact target passed (1), all parameters passed (30), and the harness, structural, cleanup and runner batch passed (255). The batch included arrival, hold, report, final-guard and route-shape tests, the transfer lapse regression, request cancellation, connection quarantine, shard partition, runner isolation and real-server identity checks. Temporary control methods were process-local. The target, authorization module, harness, meter, conftest, arrival tests and runner matched their exact checkout bytes afterward.

**Garbage placement and mutations.** The archived matrix distinguishes old wall time, pause credit, pre-test settling and final freezing. The early pre-test attempt collected on a preparation request before any gate and remains inconclusive. On the final harness the retained plugin's before/after-entry allocations can themselves consume the budget, because the constructor timestamps arming before either allocation. In the re-review, pre-test debt passed with a 0.015 s checkout collection. The retained in-race placement failed, with arrival at +3.527 s. To isolate collection cost, a second control prepared the cycles **inside the test but before constructing the gate**, then required the waiter to be blocked on that event and the checkout to start before the 0.6 s deadline. Without debt, checkout collection ran from +0.229 to +0.246 s and arrival at +0.258 s passed. With debt, the collection ran from +0.203 to +1.509 s, observation found no arrival at +1.51 s, and the actual +1.524 s arrival was late. Disabling only the final refusal independently failed **201 vs 403**, both plain and with settled pre-test debt. Gate placement, external lapse, refusal, durable rollback and retry semantics carry forward.

Inspection of the retained final mutation script and output confirmed 5 unit failures for M1, one apiece for M2/M3/M4/M5/M7 and two for M6. M4 also failed the induced-debt target. The earlier surviving M3 and the pre-commit inconclusive crossing case in §12.6 remain historical. These mutations do not cover interrupted publication, collector startup, frozen session state or task visibility.

**Tooling — execution PASS, documentation correction required (Low).** `438103f4caaca770ca00a4de7cb89a148c561cce` sets the local default to CI's eight. The fresh default partition-only run reproduced all eight final shard sizes. Whole files are assigned disjointly and all their cases preserved. The runner launches one PostgreSQL cluster and one pytest worker per shard concurrently. Its partition check separately launches nine collection processes. `--shards 4` repartitions the suite four ways and runs four workers. There is no independent worker cap for the eight-way grouping. CLAUDE.md and the §6.3 opening reflect the requested default. DEVELOPMENT.md §6.3 still describes four servers plus four workers at startup and in the Windows job, including an eight-process cleanup count. The runner module's Windows description also still says four. The final run demonstrates one successful eight-worker execution. The review host reports 16 logical CPUs and 31.2 GiB of RAM. Peak memory and a controlled eight-vs-four resource comparison were not recorded.

| Full-run evidence | Disposition |
|---|---|
| Original A and B, and the earlier correction | A and B each had 11,673 passed, 6 skipped and 1 E4 failure. All six manifest hashes matched. Neither captured GC timings. A remained unreached at gate capture, B fired during capture. Isolated passes, the separate instrumented failure, the main probe's own diagnostics failure and missing detailed main standalone logs retain the limits in §§12.4–12.5. No C11 causal or frequency difference was established. The earlier correction at `7fdd656` passed 11,679 with 6 skipped. |
| Gate-entry settling, `21a03822` | 11,691 passed, 6 skipped, 3 failed in 45m59s. One transfer-role expiry and two elapsed-time assertions failed. |
| Pre-test settling without freezing, `9e8f783f` | 11,696 passed, 6 skipped in 1h18m24s, four shards. |
| Final executable, `4423d3f670102bc01d32991b5d1cb67dc95baa6a` | **11,697 passed, 6 skipped, 0 failed** in 19m31s, eight shards. The summary and eight retained pytest logs agree. All 11,703 collected cases executed. The records-only child preserves those executable bytes. **§12.2 full-backend run requirement satisfied for this revision.** |

The different shard grouping and freeze strategy changed together between the last two full runs. Their wall times cannot isolate the effect of freezing. Other wall-time waits retain the limits in §12.6.7. No full shards were repeated for this re-review.

### 12.8 Correction of the E4 re-review findings (Opus, 2026-12-01)

**Status.** The findings left open by §12.7 are **corrected, pending independent confirmation**: interrupted arrival publication, the observer's unbounded wait on the marker's lock, collector startup cleanup, freeze ownership, task visibility, reclamation that depended on a later full settle, and the runner documentation. The findings §12.7 closed stay closed: §12.5 findings 1–3 and finding 4's raising-body case. No GC-time credit was restored. §12.5 and §12.7 stand unchanged as history. S01 and S02 keep **PASS WITH VERIFICATION LIMITS**; no regression of either was demonstrated. No production code changed: `src/` is identical to `38863655`.

**Baseline and commits.** HEAD equalled origin at `b10749beb74580c166264443d862698571b3502c`, with Luna's §12.7 and register edits uncommitted. Those were committed first, byte-identical to the worktree copies (SHA-256 compared before and after).

| Commit | Content |
|---|---|
| `9b3a3a0c643cc2cc10d385bc60b9d7705306a2d2` | Luna's §12.7 and register edits, verbatim |
| `21daaa3a07037d00e68c5306b164677b9b7d4cf5` | Correction: explicit arrival publication, settling without freezing, session-end cleanup, helper startup, runner documentation |
| `8248eeeb1d822cc7203e4956ae69267da4adb900` | Test fix: the session probe no longer inherits the shard partition — **final executable code** |

Review range: `b10749be..` this records commit. The correction alone is `9b3a3a0c..8248eeeb`.

#### 12.8.1 Regressions written first, against the unchanged harness

The new cases in `tests/unit/test_gate_arrival_deadline.py` were run against the `b10749be` harness and test helper before any harness change. Nine failed:

| Case | Observed on `b10749be` |
|---|---|
| Publication interrupted at entry to `event.set()` | time recorded (`at()` returned a value) although nothing was signalled; the waiter would pass it; a retry could not signal |
| Publication interrupted just after `event.set()` | same: the time stood as an arrival |
| Observer while a marker stalls in its clock | the observer waited on the marker's lock until the test's 5 s failsafe released it |
| Second marker while a first stalls | no bound existed (the case cannot run without one) |
| Settling, then the deadline report's tasks | a pending named task on an open loop vanished: `(no open asyncio event loop reachable)` |
| Caller's frozen cycle across 60 settles (fresh interpreter) | the caller's frozen object was reclaimed and the frozen count changed |
| Pass, fail, interrupt and pass-again sessions in one interpreter | after the first session: 25,080 → 65,741 frozen objects, the caller's frozen object reclaimed, `_on_gc` left in `gc.callbacks`, the three class-level listeners left installed |
| Collector startup failure, GC initially enabled and disabled | "cannot join thread before it is started" replaced "can't start new thread"; GC left disabled |

My first draft of the frozen-object probe had a name error in its own script; it was corrected and both probes were rerun on the unchanged harness before any change (outputs kept).

#### 12.8.2 Design

- **Collection policy.** The pre-test settle is a plain `gc.collect()` in the same `tryfirst` `pytest_runtest_setup` hook, so it still runs before the item's fixtures, expiry fixtures included. `gc.freeze()` and `gc.unfreeze()` are gone. A collection skips frozen objects and does not change the automatic-collection setting or thresholds, so caller-owned frozen objects and GC state are left alone, and the deadline report again sees every live object. When the session ends (passed, failed or interrupted, through `pytest_unconfigure`), `http_race_support.end_session` removes the harness's own interpreter state: the GC callback and the three class-level SQLAlchemy listeners (`deadline_diagnostics.uninstall`). It also forgets the settle state. The next race test's settle installs them again, so a later in-process session keeps its diagnostics. The completed-collection total is kept, so it stays monotonic.
- **Arrival publication.** `Arrival.mark` reads the clock (the arrival time), sets the public signal, and only then publishes the time: one assignment, the commit point. If anything interrupts it before that assignment, the signal it may have set is withdrawn and nothing is published. The attempt fails closed and a retry starts over.
  - **Observer.** It reads the published value without a lock and waits on a private event set after publication. A marker that stalls before publishing therefore never holds it: at the deadline the observer judges what is published then.
  - **Second marker.** It waits at most `MARK_LOCK_SECONDS` for the marking lock, then gives up without publishing.
  - **Verdict.** Published and marked at or before the deadline passes, whenever observed. Late or unpublished fails, and a signal without a publication never counts.
  - **Observation time.** Reported only; a thread that cannot run still observes late.
- **Test helper.** `held_collection` drops its own reference to the held cycle before starting the collector. If `start()` raises, the release is set, the cycle broken (so no held finalizer waits for a later collection) and the original exception propagates. Only a started collector is joined, and the prior GC setting is restored in an inner `finally` on every path.
- **Diagnostics.** The GC section reports the frozen count as owned by the caller. The task section says when frozen objects were not scanned (a loop its owner froze is not listed).
- **Runner documentation (behaviour unchanged).** `docs/DEVELOPMENT.md` §6.3 and the runner's docstrings now say:
  - by default the eight partitions run as eight simultaneous pytest workers, each with its own cluster;
  - `--shards N` changes both, N partitions as N workers and N clusters, with no separate concurrency setting;
  - the partition check runs nine collection processes at once;
  - the Windows job holds every shard's server and pytest process (sixteen by default).

  The resource note no longer states four-shard figures as the default.

#### 12.8.3 Regressions kept, mechanisms removed

Freeze-specific cases (the periodic full settle reclaiming frozen cycles) were deleted with the mechanism. Non-interference guards replace them:

- the caller's frozen objects and GC state survive settling;
- passing, failing, interrupted and later sessions leave no callback, listener or added frozen object behind, and the caller's frozen cycle survives;
- the hooks are active during every one of those sessions;
- a pending task stays in the report after a settle;
- the settle happened before this test's own fixture was set up.

The frozen count is required not to *rise*. Exact equality was my first assertion, and it was wrong: a session frees by reference count some objects the caller froze (25,080 → 25,018 observed).

#### 12.8.4 Mutation controls

Each mutation was applied by exact replacement, the file restored byte-for-byte and its SHA-256 compared. The run was made on the `21daaa3a` bytes and repeated on the `8248eeeb` bytes, with identical outcomes. Every mutation was caught.

| Mutation | Caught by |
|---|---|
| AUTH production final-check refusal disabled | target fails, plain and with induced pre-test debt |
| P1 time published before the signal | 2 unit (both interruption cases) |
| P2 interrupted signal not withdrawn | 1 unit |
| P3 observer reads under the marking lock | 1 unit |
| P4 unbounded second marker | 1 unit |
| M1 verdict from the signal | 5 unit |
| M3 credit for an active collection | 1 unit |
| S1 settle freezes again | 3 unit (tasks, caller's frozen objects, sessions) |
| S2 no settle | 2 unit, and the induced-debt target fails |
| S3 no session-end cleanup | 1 unit |
| S4 hooks not reinstalled | 1 unit |
| M5 meter counts a running collection | 1 unit |
| H1 helper joins an unstarted collector | 2 unit |
| H2 held cycle left after a failed start | 2 unit |
| H3 helper does not restore the GC setting | 3 unit |

Unmutated controls: the unit file passed (30), and the target passed plain and with induced pre-test debt. The induced-debt plugin is the one retained from §12.6.

#### 12.8.5 Verification

| Check | Bytes | Result |
|---|---|---|
| Harness unit files (arrival, diagnostics, hold) | `8248eeeb` | 44 passed, twice |
| Probe with `CI_TEST_SHARD=2/2` | `8248eeeb` | 30 passed |
| Unit suite, complete | working bytes before `21daaa3a` (before the second-marker failsafe and reinstall check) | 2,483 passed, 1 failed (the environmental `test_config` case, as before) |
| Unit run with `-x` and `test_config.py` deselected | same working bytes | **Incomplete**: 2,375 passed, 109 deselected. Recorded only as an incomplete run; it is superseded by the complete run above. |
| Target, and its 30 parameters | same working bytes | 1 passed; 30 passed |
| Focused batch: the 49 harness-using files, runner/sharding/tmp-setup tests, the authorization plan guard, request cancellation and the 16 route-shape files (71 files, one process) | same working bytes | 3,096 passed, 6 skipped |
| `ruff format --check`, `ruff check`, `mypy src`, `uv lock --check`, documentation check, `git diff --check` | `21daaa3a` bytes; ruff again after `8248eeeb` | clean |
| `alembic upgrade head` then `alembic check` on a disposable PostgreSQL 18 cluster (scratch `initdb`, loopback, port 55439; removed afterwards) | `21daaa3a` | "No new upgrade operations detected" |

**Full backend runs (eight shards, kept separate).** Each ran alone on the machine.

1. **`21daaa3a`, `run-20261130-225213-33496`: FAILED**, 11,703 passed, 6 skipped, 1 failed, in 48m44s.
   - The failure was my new session probe. Its inner `pytest.main` sessions inherited the runner's `CI_TEST_SHARD`, deselected the node they name and ran nothing (exit 5).
   - I reproduced it outside the runner with `CI_TEST_SHARD=2/2` and corrected it in `8248eeeb`: the probe drops that variable and asserts the session exit codes first.
   - No harness or production failure.
2. **`8248eeeb`, `run-20261130-234412-27352`: PASSED**, 11,704 passed, 6 skipped, 0 failed, with all 11,710 collected cases executed, in **47m51s**. This is the final full run.

Earlier full runs stay as recorded in §§12.4–12.7. The `4423d3f6` run (11,697 passed, 6 skipped, 19m31s) is the run §12.7 accepted for that revision; it does not cover this code.

**Runtime cost.** The `4423d3f6` and `8248eeeb` runs both used eight shards and essentially the same suite (seven more tests here). Removing freezing took the run from 19m31s to 47m51s: shards 1–7 took 36m54s–47m31s each instead of 13m49s–19m09s, and shard 8 21m49s instead of 15m18s. Every race test's settle is a full collection over every long-lived object of a long shard process. No other memory optimization was introduced. No eight-shard run without any settling was made, so this measures freezing against not freezing, not settling against none. Peak memory was not recorded.

#### 12.8.6 Limits

- **Straddling the deadline.** An arrival whose time was read before the deadline but whose publication completed after it is judged by what the observer finds. An observer that can run at the deadline fails it. One that could not run until after the publication passes it, by its arrival time. Python cannot enforce a deadline for a thread that cannot run.
- **Withdrawn signal.** A direct waiter on `gate.reached` outside `wait_reached` could have woken in the instant before an interrupted publication withdrew its signal. The verdict is unaffected; such waits remain wall-time waits (§12.6.7).
- **Hooks after session end.** Removing the class-level listeners means a request thread still running after the session ends (a retained gate listener's worker) is no longer recorded by the report. Nothing reports after the session ends.
- **Caller-frozen objects.** These remain invisible to `gc.get_objects()`. The report now says how many were not scanned.
- **Frozen-count invariant.** The guard requires no rise, not equality (see 12.8.3).
- **Unchanged limits.** Settle selection by module dependency, settling not bounding a collection the test itself triggers, and the other wall-time waits remain as in §12.6.7 and §12.7.
- **Not done.** Independent confirmation of this correction, exact-head CI and the checkpoint PR. No PR, CI-gate waiver, consumers, browser or AX checks, pilots or acceptance.

Evidence (gitignored): `.tmp/c11-e4-investigation/rereview-correction-20261201/` contains:
- the regression outputs before the fix;
- the mutation script and both outputs, with pre-mutation hashes;
- the probe shard reproduction and fix;
- the unit, target, focused-batch, static and Alembic outputs;
- both full runs' summaries and shard logs.

### 12.9 Independent confirmation of the remaining E4 findings (Codex, 2026-12-01)

**Harness verdict — CHANGES REQUIRED.** An arrival first published after expiry can pass. Session cleanup can also change a still-running request's outcome or remove diagnostics from a live outer session. **Full-backend run — SATISFIED for `8248eeeb`.** The records-only child preserves that executable revision. S01 and S02 retain **PASS WITH VERIFICATION LIMITS**. Exact-head CI remains outstanding.

**Provenance.** The initial worktree was clean on `phase15/completion`. HEAD and its local upstream ref agreed. Git verified the following direct-parent chain in order.

| Revision | Scope |
|---|---|
| `b10749beb74580c166264443d862698571b3502c` | Review baseline |
| `9b3a3a0c643cc2cc10d385bc60b9d7705306a2d2` | Prior independent review and register only |
| `21daaa3a07037d00e68c5306b164677b9b7d4cf5` | Test harness, conftest, diagnostics, regression tests and documentation, including runner docstrings |
| `8248eeeb1d822cc7203e4956ae69267da4adb900` | Nested-session regression test correction only |
| `89000357e24a0b619ac12777fcd5bec5b2994aad` | Correction record and register only |

The production tree matches `38863655`. The E4 target and its authorization, rollback and HTTP retry assertions are unchanged.

#### Arrival verdict and termination

**Deadline discrimination — OPEN (Medium).** The successful mark becomes visible to `at()` at `self._published = at` in `tests/http_race_support.py:137`. This is the linearization point for a successful publication. The saved clock reading occurs earlier at line 134, before even the public signal. Either step between the clock read and the store can be delayed or interrupted. The private event wakes observers after the store. The verdict at line 174 checks the saved time whenever it finds a published value. It cannot determine whether publication itself met the deadline.

| Controlled schedule on the real monotonic clock | Result |
|---|---|
| Hold the public event's condition lock after the marker samples +0.2 ms. Deadline +60 ms. | An observer at +69.5 ms found neither signal nor publication and failed. Neither the signal nor the commit could occur before +129.5 ms. A second observer of the **same gate and deadline**, through `StatementGate.wait_reached()`, passed. |
| Park the marker after the real public signal and before the store. Deadline +60 ms. | An observer at +63.0 ms found no publication and failed. The marker resumed at +123.5 ms. The same gate subsequently passed using its +0.2 ms sample. |
| Schedule a handoff between timeout and the waiting thread's final read. Deadline +80 ms. | The event wait had already expired and the waiter was running at +83.85 ms with no signal or publication. The marker then signalled and published its +0.38 ms sample. That **same wait** returned true at +84.00 ms. |

Delayed observation of an already committed on-time mark is valid. In these schedules the arrival was still unpublished at expiry, and the first and third schedules had no public signal either. The §12.8.6 qualification documents a reproducible false success, including when the waiter demonstrably could run. Ordinary late and missing arrivals still fail. There is no GC credit.

**Interrupted publication and retry — CLOSED for the arrival primitive.** An injected cancellation at the store line, after the public event was set, propagated, withdrew the signal and left no published time. The expired wait failed. Eight competing retries returned the same single published timestamp. Interruption after the store and before private notification left an already committed mark visible. A direct consumer of the provisional public event can still wake before it is withdrawn, as recorded in §12.8.6.

**Stalled marker — prior marking-lock defect CLOSED, termination qualified.** The observer reads publication without taking the marking lock. A competing marker's acquisition is bounded by `MARK_LOCK_SECONDS`. The stall regressions exercise both paths. A narrower handoff still depends on marker progress. Parking a publisher **after commit**, inside the real private event notification while it held the condition lock, kept an already-waiting observer in `_acquire_restore` at +303 ms on a 120 ms deadline. A fresh observer immediately read the on-time publication. The first returned only after release. This forced scheduling probe establishes where the bound ends. The normal short notification and the recorded shard runs showed no such stall.

#### Collection, diagnostics and session ownership

| Prior finding | Disposition and independent evidence |
|---|---|
| Collector startup | **CLOSED.** With automatic GC initially enabled and disabled, the original injected startup exception propagated by object identity and the prior setting was restored. The helper releases the finalizer and breaks the uncollected cycle on failed start. Only a started collector is joined. |
| Freeze ownership | **CLOSED.** Selected-item setup calls `gc.collect()` before its fixtures. The harness performs no freeze or unfreeze. The 60-settle guard preserves the caller's frozen cycle, thresholds and automatic-GC setting. Frozen counts can fall through reference counting. |
| Pending-task diagnostics | **CLOSED in the report.** An open loop's named pending task was visible after an ordinary settle. After the caller froze the loop, the task was absent and the report explicitly identified the frozen generation excluded from scanning. The “every live object” wording in DEVELOPMENT.md §6.3 and the settle docstring still overstates that coverage. |
| Runner documentation | **CLOSED.** §6.3 and the runner describe eight partitions, eight simultaneous workers, eight clusters and nine collection processes for the default partition check. `--shards N` changes partitioning and concurrency together. The Windows job description accounts for sixteen primary processes by default. |

**Session cleanup — PARTIAL (Medium).** The pass, fail, interrupt and pass-again sessions in the retained probe are sequential calls in a child interpreter. They exercise removal and re-registration. With `CI_TEST_SHARD=2/2` on the outer two-file invocation, the corrected test file passed all 30 cases and the outer partition deselected four. The named inner nodes executed with the expected exit codes 0, 1, 2 and 0. Distinct caller GC and SQLAlchemy callbacks survived independent cleanup probes.

Two schedules expose consequences of the unconditional `end_session()` in `tests/conftest.py:283` and class-listener removal in `tests/deadline_diagnostics.py:171`.

- **An outer session is still active.** A real inner `pytest.main()` called from an outer test passed, failed or was interrupted in separate runs. All four harness hooks were present in both sessions before inner teardown. All four were gone on return to the outer test, although its caller-owned callbacks survived. The existing active-collection regression then failed in the outer session for each inner exit. The same outer test passed without nesting.
- **A retained request is still active.** On deliberately failing a test with a tracked worker and an open SQLAlchemy connection, the gate retained its own listener as designed. Allowing the worker to finish before unconfiguration returned SQL result 1 and left zero reported checkouts. With the worker parked in a caller-owned statement listener across unconfiguration, it instead raised `RuntimeError: deque mutated during iteration` when SQLAlchemy resumed dispatch. With the worker parked in application code, the query completed, but checkin occurred after the diagnostics hook was removed. The next session reported one checked-out connection against a real pool count of zero. Each case used a real SQLite QueuePool in its own interpreter. The caller listener survived, and the retained gate listener was eventually removed. These are worker and diagnostic outcomes beyond the loss of post-session logging described in §12.8.6.

#### Verification and limits

- **Independent focused runs on the final bytes.** Exact E4 target 1 passed, parameter group 30 passed, and combined harness, diagnostics, cleanup, guard, E4/C11/shared structural and runner checks 274 passed against a disposable PostgreSQL 18 cluster where required. With the retained placement plugin and a 0.6 s budget, pre-test debt passed with a 0.182 s checkout collection. In-race placement failed at the gate with a 1.408 s collection. Disabling only the final refusal in memory produced HTTP 201 against expected 403 both plain and with pre-test debt. Seven checked source paths matched their Git bytes, including all five retained pre-mutation SHA-256 hashes.
- **Fail-before and mutation evidence.** The baseline regression run recorded 9 failures and 21 passes. The first frozen-object probe had a script error, and the corrected baseline rerun demonstrated frozen-object loss. The baseline second-marker case first failed on the missing bound setting. P4 on the revised code supplied the behavioral discrimination. The two mutation runs caught all 15 changes in §12.8.4, including both interruption sides, both lock waits, restored GC credit, freeze/settle/session changes, collector cleanup and removed authorization refusal. Their controls passed. None targets the gap between timestamp and publication, a genuinely nested live session, or listener removal during an active dispatch.
- **Earlier focused evidence.** The recorded 3,096 passed / 6 skipped batch and the complete unit result of 2,483 passed / 1 environmental config failure were on working bytes before `21daaa3a`. The 2,375 passed / 109 deselected unit invocation was incomplete. They remain separate from both the final focused checks and the full runs.
- **Full run on `21daaa3a`.** Eight shards, 11,703 passed, 6 skipped, 1 failed in 48m44s. The nested probe inherited the shard partition and deselected its named node. The retained two-file reproduction and fix corroborate the cause.
- **Final full run on `8248eeeb`.** Eight shards, **11,704 passed, 6 skipped, 0 failed**, all 11,710 collected cases executed in **47m51s**. The retained executable-head file, runner summary and eight per-shard logs agree. A fresh partition-only run independently verified all 11,710 cases across 502 files. This satisfies the existing §12.2 full-backend run requirement on this executable revision. The 11,679-pass and 11,697-pass runs count for their own revisions. No full shards were repeated.
- **Remaining limits.** The final run took 47m51s versus 19m31s for the preceding eight-shard frozen revision. Peak memory was unmeasured, and no controlled eight-shard run without settling was made. Neither figure adds a gate. The two original E4 failures lacked GC timing. The evidence establishes a GC-induced timeout mechanism and leaves historical attribution and any C11 frequency effect unresolved.

### 12.10 Correction of the §12.9 findings (Opus, 2026-12-01)

**Status.** The two findings §12.9 left open are **corrected, pending independent confirmation**:

- **Deadline discrimination (Medium).** A late publication passed on an earlier clock sample. Observations of one deadline disagreed. A waiter that had timed out was passed by its final read. An already-waiting observer was held by a marker stalled inside a notification.
- **Session cleanup (Medium).** A nested session removed its outer session's hooks. Teardown during a worker's SQLAlchemy dispatch raised `deque mutated during iteration`. A retained worker contaminated a later session's checkout report.

The DEVELOPMENT.md wording "every live object" is also corrected.

The findings §12.9 closed stay closed:
- interrupted-mark retry;
- collector startup;
- caller-owned frozen state;
- pending-task reporting;
- runner documentation.

No GC-time credit was restored, no deadline was extended, and late publication is not excused as delayed observation. §§12.5–12.9 stand unchanged as history. S01 and S02 keep **PASS WITH VERIFICATION LIMITS**; no regression of either was demonstrated. No production code changed: `src/` is identical to `38863655`.

**Baseline and commits.** HEAD equalled origin at `89000357e24a0b619ac12777fcd5bec5b2994aad`, with Luna's §12.9 and register edits uncommitted. Those were committed first, byte-identical to the worktree copies (SHA-256 compared before and after).

| Commit | Content |
|---|---|
| `c3d18fb8a60becfb46ee233b6362c41d9a612d23` | Luna's §12.9 and register edits, verbatim |
| `d5a6917ec9a30c72ca0578ad9de41b3c20419434` | Correction: claim-based arrival publication, session-scoped diagnostics, regressions, DEVELOPMENT.md — **final executable code** |

Review range: `89000357..` this records commit. The correction alone is `c3d18fb8..d5a6917e`.

#### 12.10.1 Regressions written first, against the unchanged harness

The new cases in `tests/unit/test_gate_arrival_deadline.py` were run against the `89000357` harness, diagnostics and conftest before any of them changed. They reproduce the §12.9 schedules through the API the old and new code share: `mark`, `at`, `event`, `wait_published`, the injectable clock and `pytest.main`. Eight failed; three guards passed.

| Case (Luna's schedule) | Observed on `89000357` |
|---|---|
| The public event's condition lock held while the marker publishes (schedule 1) | the observer at the deadline failed, `(False, None)`; a later observer of the same deadline passed, `(True, +0 s sample)` |
| The marker parks just after setting the public signal (schedule 2) | same disagreement |
| An early clock sample published after the deadline | same disagreement |
| A waiter whose wait expired, a publication landing before its final read (schedule 3) | an independent look at the deadline failed; the waiter then passed on the early sample |
| A marker parked inside the post-publication notification, holding its condition lock, with an observer already waiting | the observer was held 4.88 s past its 120 ms deadline, until the test's failsafe released the marker |
| A real nested `pytest.main()` (pass, fail, interrupt) inside an outer test | the hooks were gone on return (`[[], []]`), and the outer race test failed |
| The session ends while a worker is parked inside a caller-owned class-level statement listener | the worker resumed with `RuntimeError('deque mutated during iteration')` |
| A worker holding a pooled connection in application code across the session end, with a retained request and an open loop | while the worker ran, the next session counted its checkout, request and task as its own. After the worker finished, the next session still reported `1 connection(s) checked out` against a real pool count of 0 |
| Guards (passed): a mark parked on entry, judged once (×2); eight competing markers | — |

Two corrections to my own first draft of these tests, before any harness change:
- **Comparison.** The first draft compared arrival times as well as verdicts. That failed the on-entry guard spuriously: the arrival was absent at the deadline and recorded late afterwards, so both looks were the same failure but the times differed. The tests now compare verdicts, and accepted times only when the verdict is on time.
- **Stall point.** The first notification case stalled the public signal, which on the old code precedes publication, so it showed a different failure. It now stalls only a notification made after publication, which is Luna's case.

Both reruns were on the unchanged harness. The outputs are kept.

#### 12.10.2 Design: the linearization point

`tests/http_race_support.py::Arrival` is built from three standard primitives.

- **Publication, the linearization point, is the claim:** `self._claim.acquire(blocking=False)`.
  - It is an atomic test-and-set that the first `mark()` wins. It never blocks and is never released.
  - It is the first statement of `mark()`, so nothing is signalled, stored or half-done before it.
  - An interruption before it leaves nothing, and a retry starts over. Whether it has happened is observable without a lock (`committed()`).
- **The recorded time is a clock reading taken after the claim was seen.** It is therefore an upper bound on the publication instant, never an earlier sample of an attempt.
  - The first party to find the claim without a recorded time takes the reading and stores it with one atomic single-assignment, `dict.setdefault("at", …)`. That party may be the marker right after claiming, a competing marker, or an observer (`record()`).
  - The first stored reading is the arrival time for good.
- **The verdict:** on time exactly when published with a recorded time at or before the deadline, which proves the publication was at or before it too.
  - Each look reads the clock *first* and only then checks for a publication. A look that finds nothing once its clock is strictly past the deadline proves that any later publication is late, and a later look records a later time.
  - Every look at one deadline therefore makes the same judgement, including a waiter's final look after its wait timed out.
  - A publication before the deadline observed late still passes; a publication after it fails even if `mark()` was entered before it.
- **Notification never decides a verdict.**
  - The publisher releases `_wake` once (a `threading.Lock` held since construction), then sets the public `event` (`StatementGate.reached`).
  - A waiter blocks only in `_wake.acquire(timeout=…)`, a C-level wait bounded by its own deadline. On waking it releases the lock again to pass the wake on.
  - No marker holds a lock across any work a waiter waits for. A marker that stalls inside `event.set()`, even holding the event's condition lock, delays no verdict.
- **Interruption and retry.**
  - Interrupted after the claim, the publication stands. It cannot be withdrawn: an observer may already have judged it.
  - An observer records the time if the marker did not.
  - A retry completes the notification and returns the one recorded time.
  - Competing markers never wait for each other.
- **Simplification.** The marking lock, `MARK_LOCK_SECONDS`, the signal rollback and the private `Event` are gone.
  - `threading.Event`, `Condition`, `Semaphore` and `concurrent.futures.Future` all wake a waiter through a Python-level condition. The waiter must then reacquire that condition's lock before returning, which is unbounded, and that is the hold §12.9 reproduced. So an `Event` is kept only as the public signal, which no verdict uses.
  - The claim and the wake are plain locks, and the time is a single-assignment dict entry.

#### 12.10.3 Design: diagnostic ownership

The report's three class-level SQLAlchemy listeners and its collection callback are installed once per process (`deadline_diagnostics.install`) and **never removed**: removing a class-level listener mutates the deque that every engine iterates while dispatching. What they record is scoped instead.

- **Recording sessions.** Each pytest session owns one, keyed by its config object (`begin_session` at `pytest_sessionstart`, `end_session` at `pytest_unconfigure`, through `tests/conftest.py`).
  - Sessions stack, and an in-process `pytest.main()` nests its own inside.
  - Ending a session removes only its own entry, wherever it is in the stack. The enclosing session stays current, and no listener is touched.
  - When no session remains, the event tail is dropped.
  - `last_settle()` is kept per session.
- **Attribution.**
  - Checkouts and events are tagged with the session current when they happened.
  - Requests and gates are tagged when constructed (`register`).
  - Event loops already open when a session began are remembered in a weak set.
  - A report lists the current session's entries, and lists apart, as an earlier session's, what an earlier or enclosing session left running: checkouts, requests, gates and loops.
  - A checkin is always seen, whenever it happens, so a worker that finishes between sessions leaves no stale checkout.
- **Deliberate change from §12.8.** §12.8 removed the hooks at session end, so that a session left no harness state in the interpreter. That removal is the §12.9 defect.
  - The listeners and the callback now persist, registered exactly once.
  - What a session leaves behind is: no open recording session, no recorded checkout of its own, an unchanged collection setting and switch interval, and an untouched caller frozen cycle with no added frozen objects.
  - The sequential pass, fail, interrupt and pass-again guard asserts exactly that.
- **No runner change.** The request runner, gate listener retention and the settle are unchanged apart from tagging.

#### 12.10.4 Regressions kept, replaced and added

- **Kept unchanged:**
  - late arrival, early arrival, boundaries, the never-reached case and a signal without publication;
  - the GC accounting and no-credit cases;
  - the settle wiring, its GC setting and its module selection;
  - pending-task visibility and caller frozen state across 60 settles;
  - the collector-helper cases, the gate verdict cases and the diagnostics unit tests.
- **Replaced (they pinned deleted internals or reversed semantics):**
  - the two signal-rollback interruption cases. They are now an interruption on entry (nothing left, retry publishes) and interruptions in the clock, at the signal and after the signal (the publication stands, an observer records its time, the retry completes it, and no signal ever stands without a publication);
  - the stalled-clock observer case, now covered by the judged-once cases;
  - the bounded second marker, now "a second marker never waits for a stalled first";
  - the sequential sessions guard, now asserting a closed recording session and hooks registered once instead of hooks removed.
- **Added as discriminating guards:**
  - a look reads the clock before it checks. A publication lands, before the deadline, between a look's clock reading and its check, and the deadline passes before the look ends. That look and a later look must both pass;
  - the nested probe asserts that the outer recording session is current again after the inner one ends.

#### 12.10.5 Mutation controls

Each mutation was applied by exact replacement. The file was then restored byte-for-byte and its SHA-256 compared, and all five touched files matched their pre-mutation hashes afterwards. The runs were on the bytes committed as `d5a6917e`. Every mutation was caught.

| Mutation | Caught by |
|---|---|
| AUTH production final-check refusal disabled | target fails, plain and with induced pre-test debt |
| A1 time sampled before the claim (early sample) | 3 unit (after-clock-sample judged-once and timed-out waiter, interruption in the clock) |
| A2 a look checks before reading the clock | 1 unit (look order) |
| A3 waiters wait on the public signal's condition | 1 unit (stalled notification) |
| A4 signal set before the claim | 3 unit (interruptions after publication) |
| A5 a competing marker waits for the first | 1 unit |
| A6 verdict from the signal | 12 unit |
| A7 credit for an active collection | 1 unit |
| L1 the session end removes a class-level listener | 3 unit (sequential, nested, dispatch) |
| L2 ending one session ends every session | 1 unit (nested) |
| L3 checkouts not attributed to their session | 1 unit (retained worker) |
| L4 event loops not attributed to their session | 1 unit (retained worker) |
| S1 settle freezes again | 4 unit |
| S2 no settle | 1 unit, and the induced-debt target fails |
| M5 meter counts a running collection | 2 unit |
| H1 helper joins an unstarted collector | 2 unit |
| H2 held cycle left after a failed start | 2 unit |
| H3 helper does not restore the GC setting | 3 unit |

Unmutated controls: the unit file passed (43), and the target passed plain and with induced pre-test debt. The induced-debt plugin is the one retained from §12.6.

#### 12.10.6 Verification

| Check | Bytes | Result |
|---|---|---|
| Harness and diagnostics unit files | `d5a6917e` | 47 passed |
| Diagnostics database tests, the three S5-E2 harness users, harness unit files | working bytes before the `end_session` id fix, the `current_session` race fix and the two added guards (superseded for those files by the 47 and 165 rows) | 159 passed |
| Target, and its 30 parameters | `d5a6917e` | 1 passed (control); 30 passed |
| Runner, sharding and tmp-setup tests, authorization plan guard, request cancellation, diagnostics (database and unit), arrival file | `d5a6917e` | 165 passed |
| Documentation check, `uv lock --check`, `git diff --check`, `ruff format --check`, `ruff check`, `mypy src` | `d5a6917e` | clean |
| `alembic upgrade head` then `alembic check` on a disposable PostgreSQL 18 cluster (scratch `initdb`, loopback, port 55439; removed afterwards) | `d5a6917e` | "No new upgrade operations detected" |

**Full backend run (eight shards), on `d5a6917e`, `run-20261201-020220-31976`: PASSED.**
- 11,717 passed, 6 skipped, 0 failed; all 11,723 collected cases executed.
- Elapsed **53m23s**. Shards 1–7 took 40m32s–52m57s each, and shard 8 took 24m26s.
- It ran alone on the machine, after the mutation and focused runs had finished.

The `8248eeeb` run (11,704 passed, 6 skipped, 47m51s) is the run §12.9 accepted for that revision only; it does not cover this code. The earlier full runs stay as recorded in §§12.4–12.9.

This suite has 13 more cases than the `8248eeeb` run. The 5m32s longer elapsed time is about the same as the shard-to-shard spread seen before. No cause was isolated, and none is claimed.

#### 12.10.7 Limits

- **A conservative failure remains possible.** A marker that claims before the deadline but stalls before recording its time, across the deadline, while an observer looks, is judged by the observer's own reading, which is later. It therefore fails. This fails closed and every look agrees. The window is the claim and one clock read.
- **Delayed observation.** A publication recorded on time and observed late passes. That is not lateness excused: the recorded time follows the publication.
- **Clock comparisons use the arrival's own clock.** That is `time.monotonic` except in boundary tests. The CPython atomicity of `Lock.acquire(blocking=False)` and `dict.setdefault` with a `str` key is relied on (also per-object atomic in free-threaded builds).
- **Lost wakes.** An interruption between taking the one-time notification and releasing `_wake` leaves waiters to wake at their own deadline. They then find the publication and judge it by its recorded time, so only latency changes.
- **Direct waiters.** A direct waiter on `gate.reached` still uses `Event.wait`, which a marker stalled inside `event.set()` can hold. No verdict uses it. The gate's hold, `Request.wait`, direct `reached` waits and blocked-session waits remain wall-time waits (§12.6.7).
- **Process-level hooks persist.** After the last session ends they remain registered and record outside any session; nothing reports then. The report attributes event loops by whether they were open at the session's start. A loop created in an enclosing session's test after a nested session began is shown as the nested session's.
- **Caller-frozen objects.** These remain unscanned and are counted (DEVELOPMENT.md §6.2 now says so).
- **Unchanged limits.** Settle selection by module dependency, settling not bounding a collection the test itself triggers, the runtime cost of a plain settle (§12.8.5), unmeasured peak memory and the unresolved historical attribution remain.
- **Not done.** Independent confirmation of this correction, exact-head CI and the checkpoint PR. No PR, CI-gate waiver, consumers, browser or AX checks, pilots or acceptance.

Evidence (gitignored): `.tmp/c11-e4-investigation/rereview2-correction-20261201/` contains:
- Luna's pre-commit hashes;
- the regression outputs before the fix and their rerun;
- the mutation script and output, with pre-mutation hashes;
- the focused, target, static and Alembic outputs;
- the full run's summary and shard logs.

### 12.11 Independent re-review of arrival and session diagnostics (Codex, 2026-12-01)

**Shared harness — CHANGES REQUIRED. Full-backend run — SATISFIED on the final executable revision.** The correction prevents a late claim from passing and protects an observer during stalled notification. A competing marker can still block, and the checkout report can still assign an earlier worker's activity to the current session. S01 and S02 retain **PASS WITH VERIFICATION LIMITS**. Exact-head CI remains outstanding.

The worktree started clean on `phase15/completion` at its local tracking ref `origin/phase15/completion`. Git verified each direct parent below. Both records commits touch only this plan and the register.

| Revision | Scope |
|---|---|
| `89000357e24a0b619ac12777fcd5bec5b2994aad` | Review baseline |
| `c3d18fb8a60becfb46ee233b6362c41d9a612d23` | Independent §12.9 review records |
| `d5a6917ec9a30c72ca0578ad9de41b3c20419434` | Final executable correction in the HTTP harness, diagnostics, conftest, arrival regression file and DEVELOPMENT.md |
| `2e8854183d69e4d0863a48ef84b7d31651f9ca15` | §12.10 records |

#### Publication, verdict and notification

- **Late false success and changing verdict — CLOSED.** The linearization point is the successful `self._claim.acquire(blocking=False)` in `Arrival.mark`. The primitive is a never-released Python thread lock. CPython 3.12 makes a zero-time native acquisition. In 3.13/3.14 the mutex tries an atomic compare-and-exchange and returns failure at zero timeout before parking. The clock sample supplied to the exact built-in dictionary's `setdefault("at", ...)` follows a positive claim check. The single string key, float value and absence of any overwrite or deletion matter. The GIL protects the 3.12 dictionary operation. Free-threaded CPython uses a dictionary critical section. This gives one stored value without making the whole method lock-free. The project declares Python ≥3.12 and CI selects 3.12. These implementation conclusions cover CPython. [3.12 lock implementation](https://github.com/python/cpython/blob/v3.12.13/Modules/_threadmodule.c#L98) · [3.13 mutex](https://github.com/python/cpython/blob/v3.13.12/Python/lock.c#L48) · [3.14 dictionary critical section](https://github.com/python/cpython/blob/v3.14.2/Objects/clinic/dictobject.c.h#L147)
- `await_arrival` reads the clock before checking the claim. If an expired look still finds no claim, every later claim and its recorded time follow that look. If the look finds a claim, it uses or installs the one time. No GC credit enters the comparison. The returned observation time is separate. The equality boundary passes. Entry interruption leaves a clean retry. Interruption in the clock leaves an assistable claim. Interrupted public notification leaves the record intact. In a separate probe an interruption just before `_wake.release()` left the private wake locked even after retry set the public event. An already-waiting observer returned the correct verdict at its own timeout.
- **Conservative false failure — confirmed limitation.** The timestamp is an upper bound on claim time. With a 75 ms deadline, a writer claimed and sampled within 0.2 ms, then parked before storing. An early assisting observer made all eight later observers pass. In a fresh trial a first observer after expiry stored +105–109 ms. All eight failed, including after the writer returned its earlier sample to `setdefault`. Recorded-on-time arrivals pass on delayed observation. DEVELOPMENT.md §6.2's unconditional statement that a pre-deadline publication passes is stronger than the implementation. This conservative outcome preserves the value of a pass but can reject a genuinely timely claim. The interval extends through the winning store and has no wall-time bound.
- **Waiting observer — CLOSED. Competing marker — OPEN (Medium).** Every `mark()` calls `self.event.set()` at `tests/http_race_support.py:148`, including a marker that lost the claim and found both the timestamp and private wake complete. A trace paused the first marker inside the real `Condition.notify_all` while it owned the public event's condition. A second marker was still blocked in `mark → Event.set → Condition.__enter__` after 150 ms. An observer returned immediately. Only releasing the first marker let the second return the same timestamp. The condition acquisition has no timeout. A5 stalls the first marker in its clock, and A3 tests an observer. Neither covers this combination.
- The same controlled schedules ran against the unchanged arrival class and verdict function on Windows CPython 3.12.13, 3.13.12 and 3.14.2 with the GIL, and 3.13.14 and 3.14.6 with the GIL disabled. Each produced one timestamp for eight racing markers, two failures for an expired empty observation followed by a late mark, and the competing-marker stall. The free-threaded probes exercised the primitive and its observer only.
- **Deadline callers.** The E4 corpus uses `gate.wait_reached()` at its deadline decisions, including before the lapse. Direct event reads remain in other suites. For example, E3's `reach` accepted a marked `NthGate` for which the shared armed-deadline verdict was false. E3 explicitly uses a longer setup patience. S5-E5 uses the event to establish a parked request and then checks actual blockers. S5-E2's recipient-expiry schedule separately queries database time and verifies the row is live at the required stage. These reads establish order or provide a setup watchdog. They do not certify arrival by an armed deadline. No bypass of the E4 deadline or authorization verdict was found.

#### Process-lifetime diagnostics

| Finding | Disposition and independent evidence |
|---|---|
| Nested sessions and teardown during dispatch | **CLOSED after installation.** Passing, failing and interrupted inner pytest runs restored the original outer session ID and left its listeners and collection callback usable. Ending the outer session removed its recording and settle entry. An in-flight SQLAlchemy dispatch survived teardown. Repeated ordinary initialization left one harness callback and the three class listeners. A distinct caller listener and GC callback survived with GC enabled state, thresholds and caller-frozen state preserved. The child probes scrub `CI_TEST_SHARD`. |
| Retained-worker attribution | **OPEN (Medium).** `_on_checkout` and `_record` use the process's current session. A real harness request held a SQLite QueuePool connection in A, resumed in B, executed, checked in, then checked out again and executed. The request retained A's ID. B's report counted its new checkout as B's and showed all four events under B, including the old checkout's checkin. B had started no request. The final normal checkin cleared the entry and the real pool count returned to zero. L3 covers a checkout held continuously across the boundary. The retained regression releases that worker between sessions. Neither tests resumed SQL work during B. |
| Closed-session retention | **OPEN (Medium).** Request, gate and engine registries and the pre-existing loop snapshot are weak. The SQL event and long-GC tails are capped at 4,000 and 64. The last session clears the event tail, which outside activity can refill within that bound. Checkout metadata at `tests/deadline_diagnostics.py:216` has no cap and is removed only on checkin. In a fresh interpreter, 32 distinct real connections were detached and closed outside a session. Every pool reported zero. After disposal and collection all 32 weak record references were dead, yet the next session reported 32 earlier workers' outstanding connections. These were stale ID-keyed metadata, not live connections. SQLAlchemy detach is also used by the production advisory-lock cleanup fallback at `src/dnd_ai/commands/integration.py:1090`. No production failure on that exceptional path was observed. |
| Installation and outside-session safety | **Normal repeated installation confirmed. Cold initialization has two limits.** `install` sets `_INSTALLED` before registering any hook. Interrupting before the second registration and retrying left only checkout installed. An ordinary successful query returned its connection, but diagnostics kept it checked out. Separately, importing the harness for the first time during a caller's already-running class-level statement dispatch raised `RuntimeError('deque mutated during iteration')` in that request. A subsequent query succeeded. First registration already mutated class listeners at baseline. Permanent registration removes this hazard from session teardown and subsequent ordinary initialization. The interruption leaves a partially installed observer for the interpreter lifetime. |

The loop snapshot distinguishes loops open at session start. It cannot establish the owner of a loop an enclosing worker creates after an inner session starts. The earlier collector-startup, frozen-state ownership, pending-task coverage (with caller-frozen exclusions), clean retry and runner-documentation findings stay closed.

#### Regression, authorization and backend evidence

- **Baseline and mutations.** The corrected baseline rerun recorded eight failures and three passing guards (two entry schedules and eight-way publication). The first draft's comparisons and stall placement remain superseded. The 18 mutation outputs show failures on the intended checks for AUTH, A1–A7, L1–L4, S1–S2, M5 and H1–H3. The unmutated controls passed. The five retained pre-mutation SHA-256 values match the reviewed working files. The mutation driver records summaries rather than enforcing a failing exit code for each mutant. The individual failure outputs establish the kills. They do not cover the notification and attribution schedules above.
- **Late fixes.** The historical 159-pass batch predates the session-ID return fix, the concurrent session-end lookup fix and the two guards. Section 12.10 assigns 165 passes to the correction. Its retained focused log contains only the summary line. The full run has a separate executable-head record and eight shard logs. This review reran both harness and diagnostics unit files (47 passed) and the broader focused batch (287 passed), including lifecycle, runner, sharding, E4, guard and structural checks. These counts overlap. With the outer two-file invocation explicitly set to `CI_TEST_SHARD=2/2`, all 43 arrival-file cases passed and the four diagnostics cases were deselected. The named inner nodes and restored outer-session ID were exercised on final bytes.
- **Authorization discrimination.** The target passed alone and all 30 parameters passed. The target also passed with induced pre-test debt. Placing that debt inside the test produced a genuine failed 0.60 s deadline, observed at +1.96 s. A process-local bypass of final refusal returned HTTP 201 against expected 403, both plain and with pre-test debt. Gate placement, lapse, rollback and retry assertions match baseline. Production `src/` matches `38863655`. No production mutation was left on disk.
- **Backend requirement — SATISFIED for `d5a6917e`.** The retained executable-head file, runner summary and eight individual pytest logs agree on **11,717 passed, 6 skipped, zero failed, all 11,723 collected cases executed in 53m23s**. A fresh collection-only partition check found exactly those shard counts in 502 files, disjoint and complete. HEAD changes only records after that run. Earlier full runs, including 11,704 passed and 6 skipped on `8248eeeb`, cover their own revisions. No full shards were rerun. The 5m32s difference is unexplained, peak memory unmeasured, and the original E4 timeouts lacked GC timing. No C11-specific cause or frequency change was established. The independent slice passes stand. Exact-head CI is still outstanding.

### 12.12 Triage and bounded correction of the §12.11 findings (Opus, 2026-12-01)

**Status.** The §12.11 open items are triaged with the [grading rubric](grading.md) (test, harness and verification track) and DEVELOPMENT.md §10 ("reopen only for concrete production risk, false results, persistent external-state leaks or repeatable CI instability"). **None is a C11 blocker on its own.** None yields a false verdict or a false authorization result, and §12.11 confirmed the E4 authorization discrimination independently.

The one existing requirement these items engage is §12.2:
- item 1, "corrections confirmed": the bounded corrections below need Luna's confirmation;
- item 2, "one full backend shard run on the final executable code": the correction changes executable test code that every shard loads.

No merge gate is added. S01 and S02 keep **PASS WITH VERIFICATION LIMITS**. No production code changed: `src/` is identical to `38863655`. The closed §12.11 items stay closed:
- the late false success and changing verdict;
- the waiting observer;
- nested sessions and teardown during dispatch after installation;
- collector startup, frozen-state ownership, pending-task coverage and clean retry;
- runner documentation.

| Commit | Content |
|---|---|
| `8defd2056864cfb4b5dea9d36768311b91760938` | Luna's §12.11 and register edits, verbatim (SHA-256 compared) |
| `2e648faf07d51bfed01e2578f9d4e5142a8dec6a` | Bounded correction of the five §12.11 items |
| `900601ef91345b54d620b7e4f156b06071ab380c` | Test fix for the failure of the `2e648faf` full run (12.12.6) — **final executable code** |

Review range: `2e885418..` this records commit. The corrections alone are `8defd205..900601ef`.

#### 12.12.1 Classification

The track is test/tooling for every item. The scores use the rubric's factors with that scope.

| # | Finding | Class | Score and severity | Disposition |
|---|---|---|---|---|
| 1 | Competing marker blocked inside `Event.set()` | **Execution correctness of the helper** (liveness). The verdict is unaffected: §12.11 shows the observer returning at once. | Exposure 1: one real caller marks repeatedly, `HoldAllGate` (S5-E2 transfer interactions), but its own lock serializes the marks, so a later mark finds the signal set. Impact 1: a test thread delayed. Triggerability 0: needs a first marker parked inside `notify_all`; nothing in real use does. Detection 0: a visible timeout. Blast 0. **2, Low** | **Execution defect, corrected.** Not a blocker: no false result, no repeatable CI instability. |
| 2 | Retained-worker attribution | **Diagnostic accuracy only.** No verdict reads the report. | Exposure 1 (a failure report while an earlier session's request is still running). Impact 0. Triggerability 1. Detection 1 (misleading). Blast 0. **3, Low** | **Nonblocking, corrected by explicit reporting.** No further session tracking. |
| 3 | Detached connections reported as outstanding checkouts | **Diagnostic accuracy only**, plus in-process metadata that grew without bound. It is not an external-state leak: nothing outside the process is affected. | Exposure 1 (`Connection.detach()` is used by the production advisory-lock cleanup fallback, `src/dnd_ai/commands/integration.py:1090`, which tests exercise). Impact 0. Triggerability 1. Detection 1. Blast 0. **3, Low** | **Nonblocking, corrected** (a `detach` hook). |
| 4 | Interrupted or late listener installation | **Unsupported lifecycle**, established from the callers. Every importer of the harness is a pytest test module or support module, which pytest imports at collection, before any test runs a worker. No script or production code imports it. A first import during another thread's dispatch, or an interrupt during that import, never happens in a supported run. | Exposure 0. **0, Informational** | **Nonblocking; the boundary is now explicit and enforced** (below). |
| 5 | Overstated timely-claim guarantee | **Documentation** of a conservative (fail-closed) behaviour. It never produces a false pass, and authorization evidence is unaffected. §12.10.7 understated the window as "the claim and one clock read"; it extends through the winning store and has no wall-time bound. | **0, Informational** (documentation accuracy) | **Corrected in DEVELOPMENT.md §6.2 and the `Arrival` and `await_arrival` docstrings.** §12.10 stays as history. |

#### 12.12.2 Corrections

1. **Competing marker.** `Arrival.mark` enters `event.set()` only when `event.is_set()` is false. The event's flag is set before its notification, so a marker that finds the signal already set never waits on the event's condition lock.
   - A marker stalled before setting the signal still leaves a later marker to set it: the retry completes the notification as before.
   - Publication, the recorded time and the verdict are unchanged.
2. **Timely-claim guarantee, documented one-sided.**
   - A pass is never wrong.
   - A publication whose time was recorded by the deadline passes, however late it is observed.
   - A claim made before the deadline whose time is first recorded after it fails, and every look agrees. That interval has no wall-time bound.
3. **Attribution: explicit, not further tracked.** Checkouts and events are attributed to the session current when they happen, as before. When a request an earlier session left running is still alive, the pool section now opens with "attribution is approximate". It names those requests and says that the checkouts and events below may include their resumed work.
4. **Detached connections.** A class-level `detach` hook drops a detached connection from the checkout list (the event is emitted after the connection leaves its record).
5. **Installation boundary.** The hooks are installed at one supported point, `pytest_sessionstart` in `tests/conftest.py`: before collection imports any test module, and before any test runs a worker.
   - Importing the harness installs nothing.
   - `install()` adds each hook only if it is missing, and marks installation complete only after all of them are in, so an interrupted installation is completed by the next call.
   - `deadline_diagnostics.register` refuses, with a `RuntimeError` naming the boundary, to register a gate or request when the hooks are not installed. The pytest-only lifecycle is therefore enforced rather than just labelled.
   - Nested `pytest.main()` sessions find the hooks already installed, which is a no-op.

#### 12.12.3 Regressions

These were written first and run against the unchanged `2e885418` harness. Four new cases failed:
- **Competing marker:** a second marker held by a first parked inside the public event's `notify_all` waited 5.01 s, until the failsafe released it.
- **Detach:** three detached connections were still listed as checked out.
- **Attribution:** a session-A request resumed in session B with no approximate-attribution notice.
- **Installation:** importing the harness installed every hook, and an unsupported registration was not refused.

The sequential and nested session probes also failed there, only because they now expect the `detach` hook.

One further case pins the documented conservative outcome. The marker claims before the deadline, then stalls before storing its reading; the first look comes after the deadline. Every look fails with that look's later time. It was written after the baseline run and was run only on the corrected code: it pins existing behaviour that the correction documents, not a behaviour it changes.

Kept unchanged: every timestamp-verdict case of §§12.8–12.10, the authorization discrimination target and its parameters, the GC and helper cases, and the session probes. The probes now expect four listeners instead of three.

#### 12.12.4 Mutation controls

The same procedure as §12.10.5 was used: exact replacement, then byte-for-byte restoration with SHA-256 comparison, and all three touched files matched afterwards. The runs were on the bytes committed as `2e648faf`.

| Mutation | Caught by |
|---|---|
| AUTH production final-check refusal disabled | target fails, plain and with induced pre-test debt |
| C1 a competing marker always enters `Event.set` | 1 unit (competing marker) |
| C2 no `detach` hook | 4 unit (detach, installation, sequential and nested session probes) |
| C3 no approximate-attribution notice | 1 unit |
| C4 registration without installed hooks | 1 unit (installation boundary) |
| C5 installation marked complete before its hooks | 1 unit (interrupted installation) |
| A1 time sampled before the publication (kept timestamp verdict) | 4 unit |

Unmutated controls: the unit file passed (48), and the target passed plain and with induced pre-test debt.

#### 12.12.5 Verification

| Check | Bytes | Result |
|---|---|---|
| Arrival, diagnostics and gate-hold unit files | `2e648faf` | 62 passed |
| Diagnostics database tests, the three S5-E2 harness users, authorization plan guard and pre-write guard, request cancellation, runner, sharding and tmp-setup tests, and the E4 target's 30 parameters | `2e648faf` | 297 passed |
| Documentation check, `uv lock --check`, `git diff --check`, `ruff format --check`, `ruff check`, `mypy src` | `2e648faf` | clean |
| `alembic check` | — | not rerun: no migration, model or `src/` change since `d5a6917e`, whose disposable-cluster check stands (§12.10.6) |

After the `900601ef` test fix, the arrival, diagnostics and gate-hold unit files passed again (62), and the fixed case passed under the emulation of 12.12.6.

#### 12.12.6 Full run on `2e648faf`: FAILED (kept), and its test-only cause

**Why it was run.** It was not a routine rerun. `tests/conftest.py` now installs the report's hooks in every pytest session, and every pool now carries the `detach` hook. That reaches every shard process, and §12.2 item 2 needs a full run on the final executable code.

**`run-20261201-034558-30700` on `2e648faf`: FAILED.**
- 11,721 passed, 6 skipped, **1 failed**; all 11,728 collected cases executed; elapsed 1h00m20s.
- Shards 1–7 took 43m44s–59m57s each, and shard 8 took 25m46s. That is slower than the `d5a6917e` run, with no cause isolated.

The failure was shard 5's `tests/unit/test_gate_arrival_deadline.py::test_an_arrival_during_a_collection_before_the_deadline_is_on_time`. The recorded arrival was 51 ms after its deadline (`arrived_at` 536197.0548 against `deadline` 536197.0032), so the verdict was `False`.

| Field | Assessment |
|---|---|
| Track | Test/tooling: a harness scheduling-sensitivity finding in a unit case, not an application or harness-verdict defect |
| Cause | The test armed its 5 s deadline **before** entering `held_collection()`. That helper starts a full collection on a collector thread and returns only once the collection reaches the held finalizer, after traversing the whole heap. Late in shard 5's hour-long process, that setup alone took about 5.05 s. The verdict was correct for the times given; the test measured its own setup. The gate case beside it already arms inside the collection for exactly this reason (§12.6). |
| Prior existence | Present since `21a03822` (§12.6), unexposed by the `4423d3f6`, `21daaa3a`, `8248eeeb` and `d5a6917e` runs. That the §12.11 correction made the traversal slower was **not established**; the shard-time increase has no isolated cause. |
| Reproduction | The test is unchanged, run with a reproduction plugin: a caller-owned collection callback that stalls 5.5 s at the start of the helper's collection, emulating the traversal. It failed with the same assertion, and passed without the stall. A first attempt to reproduce at scale with 60 million live objects produced only a 1.88 s collection and passed, so it is not evidence. |
| Score | Exposure 1 (a full run late in a long shard). Impact 1 (a false failure: it is never a false pass, and it cannot pass an authorization case). Triggerability 1 (timing). Detection 0 (visible). Blast 0. **3, Low.** |
| Disposition | **Corrected in `900601ef`**: the deadline is armed once the collection is held. With the emulation, it passes. Not an authorization-evidence issue. |

The run remains a **failed run** for `2e648faf`. A targeted pass of the corrected case does not convert it.

#### 12.12.7 Effect on accepted evidence

- **Unaffected:**
  - the S01 and S02 passes;
  - the E4 authorization discrimination, rerun here, AUTH mutation included;
  - the timestamp-verdict evidence: the verdict code is unchanged, only the competing marker's notification path is.
- **The `d5a6917e` full run** (11,717 passed, 6 skipped) stays valid for that revision only. It does not cover the final executable code: `tests/conftest.py`, the diagnostics hooks and the harness changed in every shard process.
- **The `2e648faf` full run failed** (12.12.6).
- **Not rerun after `900601ef`.** That commit changes one unit test's setup; every other case passed on otherwise identical bytes in the `2e648faf` run. No concern about reach remains that only another full run would settle.
- **The former §12.2 item 2 was UNMET on this head.** At the time it required a passing local full backend run after Luna's bounded re-review and before the checkpoint PR. The owner subsequently superseded that requirement in [§12.2](#122-c11-checkpoint-merge-requirements).

#### 12.12.8 Limits

- Attribution while an earlier session's request is alive is approximate by design and says so.
- A loop that an enclosing worker creates after an inner session began is shown as the inner session's.
- A harness used outside pytest is refused, not supported.
- The conservative failure of 12.12.2 remains: it is documented, not removed.
- §12.10.7's other limits stand.
- **Not done.** Luna's bounded confirmation, a passing full backend run on the final executable code (§12.2 item 2; 12.12.7), exact-head CI and the checkpoint PR. No PR, consumers, browser or AX checks, pilots or acceptance.

Evidence (gitignored): `.tmp/c11-e4-investigation/rereview3-correction-20261201/` contains:
- Luna's pre-commit hashes;
- the regressions before the fix;
- the mutation script, its output and the pre-mutation hashes;
- the unit, focused and static outputs;
- the failed full run's summary and shard logs;
- the two reproduction plugins and their outputs.

### 12.13 Independent bounded re-review of the §12.12 corrections (Luna, owner-supplied, 2026-12-01)

**Provenance.** The repository holds no review text from Luna for this re-review. The verdict below is the one the owner supplied to the implementing Claude Code session on 2026-12-01, recorded as given. The checkout was clean at `3872dea817cce44196bfcbc5044c86c96225096f` with no pending review edits.

**Verdict: PASS WITH VERIFICATION LIMITS.**
- The five §12.12 corrections are accepted, as is the revised setup of the in-collection arrival test (`900601ef`).
- 62 affected unit and helper tests passed.
- The production final-check refusal mutation failed the target as expected, with and without induced pre-test debt. The production source was restored exactly.
- The 297-test database pass of §12.12.5 remains earlier evidence; it was not independently rerun.
- At the time of this review, no full backend run covered `900601ef91345b54d620b7e4f156b06071ab380c`. The then-current §12.2 item 2 was unmet.
- The S01 and S02 passes carry forward.

History is unchanged: the `beb0ff9`, `7da1a753` and `2e648faf` full runs remain failed runs, the reviews of §§12.5–12.11 keep their verdicts, and §12.12.8's limits stand. No acceptance is granted.

### 12.14 Local shard failures after the bounded review

The retained shard logs under `.tmp/shards/` record two further attempts on 2026-12-01. Counts below sum the terminal summaries for every shard in each run.

| Run | Result | Failing case and observed failure |
|---|---|---|
| `run-20261201-081607-28264`, eight shards | 11,721 passed, 6 skipped, 1 failed | Shard 2, `test_r01_s5e5_group_routes.py::test_the_legacy_single_id_field_a_self_add_and_a_batch_of_one_hundred`. Windows reported `WinError 10055` during loopback connect while asyncio created its event-loop socket pair. |
| `run-20261201-095357-34580`, four shards | 11,721 passed, 6 skipped, 1 failed | Shard 3, `test_request_transaction.py::test_an_unkeyed_commit_time_deadlock_error_is_not_a_success`. The same Windows error occurred during loopback bind while creating the socket pair. |

Both full runs failed. The traces identify where socket allocation failed. The cause of the resource pressure remains undetermined. The earlier E4 timeouts retain their bounded attribution (§12.4–§12.5), and the separate failure on `2e648faf` retains its reproduced test-setup cause (§12.12.6). The [amended checkpoint gate](#122-c11-checkpoint-merge-requirements) applies prospectively.

### 12.15 Checkpoint PR, final-head CI and merge (bookkeeping, 2026-12-02)

**Provenance.** GitHub's PR and run records, read with `gh pr view` and `gh run view` on 2026-12-02. The verdict on `927c5104` was supplied by the owner and is recorded as given. The repository holds no review text for it or for the two S03-T01 commits.

| Event | Revision | Result |
|---|---|---|
| Draft PR #80, CI run `46704343689` | head `1bef4ed6b66ec02a3a5c0f8292209051f6259167` | **Cancelled.** Backend shards 1 to 7 were cancelled at the 30-minute job timeout with no test failure reported; shard 8 and the other six jobs passed. Kept as recorded. |
| P15-C11-S03-T01: release FastAPI's dependency-classification caches after every test | `c64f7bb533a3e48b1efb7f9c9dbbc9e1468279bb`, then `efccb315e8aa03c626eaa6ea7db437aab4161e2e` (cleanup also runs when a fixture finalizer fails) | Test support only (`tests/fastapi_cache_support.py`, `tests/conftest.py`, a pytester unit file, one [DEVELOPMENT](../DEVELOPMENT.md) paragraph). Pushed to PR #80 and merged. **No independent verdict on these two commits is on record.** This record does not assert one. |
| CI run `46777414741` | head `efccb315`, synthetic merge `91530d8154869a23a26a3364e5117c2065df0b57` | **Failed:** portal job, 3 tests: `AuditHistory` "loads more rows via the Load more button and appends them", `CharacterRelationshipsSection` "does not show a previous character's list for the next one while it loads", `terminalStates` "gives a missing world and a hidden world the same output". The other 13 jobs passed. Kept as recorded. |
| P15-C11-S03 portal correction | `927c51040c17bd025607796210b2f6993be54cec` (parent `efccb315`) | `useAuditHistory.loadMore` reads the rendered snapshot instead of a ref that a passive effect updates after the commit, so a click in that window is no longer dropped. Two tests now wait on the observed event instead of timing. **Luna: PASS** (owner-supplied): the three focused portal files passed 42 tests. The new AuditHistory regression failed on the parent for the expected dropped click. |
| CI run `46786043812` | head `927c5104`, synthetic merge `9d8c7176844846b45c283b6f66fb19485b8194b0` | **Passed**, 14 of 14 jobs on attempt 1. The slowest backend shard was shard 3, at 19.8 minutes. |
| Merge | PR #80 → `main` at `e3a42de1aec46d9cdded0d4067509163d5b3dc7a`, 2026-12-02 02:34:42 UTC, by the owner | The tree is identical to the reviewed head `927c5104`. `phase15/completion` later merged `main` back (`c29286ec`). |
| Push CI on `main`, run `46796118965` | `e3a42de1` | **Passed**, 14 of 14 jobs. |

**Effect.** The [amended checkpoint gate](#122-c11-checkpoint-merge-requirements) required complete passing CI on the final head. Run `46786043812` supplied it at `927c5104`, and C11 is merged. Merged is not accepted. Several items keep their own gates: [actor-b](work-register.md#actor-b), [profile-authority](work-register.md#profile-authority), consumers, [p15-integration](work-register.md#p15-integration) and [p15-owner](work-register.md#p15-owner). The cancelled run, the failed run, the §12.14 local failures (cause undetermined) and every earlier failed run remain on record, and a later green run does not replace them.
