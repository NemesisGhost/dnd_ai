# P15-C22 deny matrix

**P15-C22-S02-T02 (Sonnet, 2026-12-12)** under the [C22 plan](p15-c22-release-verification-plan.md#c22-s02). Written for: the S02 slice reviewer and the owner. Checklist row V-REL-03; register record deny-matrix.

This classifies how access is refused or removed, by family of operation and by actor, at candidate C22-RC1. It is not an acceptance. Findings are in the [validation record](p15-c22-validation-record.md#3-findings-log).

## 1. Accepted contracts used

| Ref | Statement | Source |
|---|---|---|
| A-DENY | Each capability source is revoked independently. A whole-character `campaign.view` deny suppresses discovery, profiles, mechanics and play from every source. An operation-specific deny blocks only that operation. | [ADR 0021 §2.9](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) |
| A-CANON | A per-character `canon.edit` deny covers public-profile drafting only (and the player-profile GM read branch). | [access control §3v](../api/ACCESS_CONTROL.md) |
| A-SRC | Per-character denies do not enter the source-read rule or the authoring reads. | [access control §3v](../api/ACCESS_CONTROL.md) |
| A-OP | A controller operation re-reads the assignment under lock; a revocation that commits first refuses it. | [ADR 0021 §2.8](../adr/0021-shared-actor-identity-control-and-authoring-responsibility.md) |

## 2. Verdict terms

- **preserve**: current behavior meets the accepted contract; a test or a recorded probe shows it.
- **mismatch**: current behavior contradicts the accepted contract; a finding is logged. `→ fixed` names the correction.
- **unresolved**: the contracts do not settle the case, or contradict each other. An owner decision is needed.
- **untested**: the contract is clear and no test or probe shows the behavior.
- **n/a**: the actor holds no such operation, or the timing does not apply (a read takes no lock and waits for nothing; its revocation applies to the next request).

## 3. Matrix at C22-RC1

"Owner" is the campaign Owner role. "Revealer" is a GM holding character reveal delegation. "Member" is an active member with no assignment for the character (a legacy relationship, a revelation audience or nothing).

### 3.1 Reads (character detail, sheet, relationships, parties, knowledge perspective)

| Actor | Deny | Revocation (next request) | Post-wait |
|---|---|---|---|
| Owner, GM | preserve for the character routes (E1, E2); GM canonical knowledge does not use a character | preserve (E3) | n/a |
| Controller | detail, sheet: preserve (E4). **Knowledge perspective: mismatch at RC1, fixed in T05 ([F-C22-017](p15-c22-validation-record.md#f-c22-017))** | preserve (E4) | n/a |
| Revealer | preserve (E2): delegation confers no character read beyond the revelation list | preserve (E5) | n/a |
| Member | detail, sheet, public tier: preserve (E6). **Knowledge perspective: mismatch at RC1, fixed in T05 (F-C22-017)** | preserve (E3, E6) | n/a |

### 3.2 Mechanics (hit points, temporary hit points, conditions, resources, items, location, build state)

| Actor | Deny | Revocation | Post-wait |
|---|---|---|---|
| Owner, GM | **mismatch at RC1, fixed in T05: whole-character deny was ignored on the GM routes, [F-C22-018](p15-c22-validation-record.md#f-c22-018)**. Operation deny: n/a (A-CANON) | preserve (E7) | preserve (E7) |
| Controller | preserve: whole deny 404, operation deny 403 (E8) | preserve (E9) | preserve (E9) |
| Revealer | n/a: delegation confers no mechanics (GM role cells apply) | n/a | n/a |
| Member | preserve: refused (E8) | n/a | n/a |

### 3.3 Narrative and build authoring

| Actor | Deny | Revocation | Post-wait |
|---|---|---|---|
| Owner, GM: character builds | **mismatch at RC1, fixed in T05 (F-C22-018)** (list, create, activate, initialize) | preserve (E3, the shared resolver) | **untested**: the build writes are finalized R01 routes, but no role-lapse test names them |
| Owner, GM: identity and portrayal authoring of a denied character | **unresolved, [F-C22-019](p15-c22-validation-record.md#f-c22-019)** (A-DENY against A-SRC) | preserve (E10) | preserve (E10) |
| Owner, GM: per-character `canon.edit` deny on identity authoring | **unresolved**: DEF-016, [F-C22-004](p15-c22-validation-record.md#31-ambiguities) | — | — |
| Owner, GM: campaign records that name a denied character (encounter, interaction, travel, event, session, party, item) | **unresolved, [F-C22-020](p15-c22-validation-record.md#f-c22-020)** | preserve (E10) | preserve (E10) |
| Controller, Revealer, Member | preserve: no authoring authority | n/a | n/a |

### 3.4 Player profile

| Actor | Deny | Revocation | Post-wait |
|---|---|---|---|
| Owner, GM | preserve: whole and `canon.edit` deny refuse the read and the copy (E11) | preserve (E11) | preserve (E12) |
| Controller | preserve: whole deny removes the branch; `canon.edit` deny does not (E13) | preserve (E13) | preserve (E12) |
| Revealer | n/a: reveal authority confers no read (E11) | n/a | n/a |
| Member | preserve: refused (E11) | n/a | n/a |

### 3.5 Publication (public profile draft and release, revelations)

| Actor | Deny | Revocation | Post-wait |
|---|---|---|---|
| Owner | preserve (E14) | preserve (E15) | preserve (E15) |
| GM, Revealer | preserve: a whole deny binds a delegated GM; `canon.edit` deny blocks saving only (E14) | preserve (E5, E15) | preserve (E15) |
| Controller, Member (no authority) | preserve: refused (E15) | n/a | n/a |
| Member as revelation audience | preserve: a whole deny suppresses every revelation kind (E6) | preserve (E6) | n/a |

### 3.6 Inventory

| Actor | Deny | Revocation | Post-wait |
|---|---|---|---|
| Owner, GM | preserve: a whole deny removes the inventory, `canon.edit` notwithstanding (E1, E16) | preserve (E16) | n/a (read) |
| Controller | preserve (E8, items) | preserve (E9) | preserve (E9) |
| Revealer | n/a | n/a | n/a |
| Member | preserve: inventory-only grant, explicit deny, whole deny (E16) | preserve (E16) | n/a |

### 3.7 Explanations

| Actor | Deny | Revocation | Post-wait |
|---|---|---|---|
| Every actor: event explanations | preserve: a discover-only or denied reader sees a generic change (E17) | n/a beyond the underlying read | n/a |
| Access manager: effective-access explanation | preserve: names the denied character and the source (E14) | preserve (E3) | n/a |

## 4. Evidence

All test files are under `tests/database/`. Runs are recorded in the [validation record](p15-c22-validation-record.md#2-results-by-checklist-row). "Probe" is a temporary test run on the task cluster and then removed; it is evidence of observed behavior, not a regression test.

| Key | Test or probe |
|---|---|
| E1 | Probe P-ROUTES: every character route with a GM under a whole deny. Character reads, revelations and both profiles answered 404. |
| E2 | `test_api_characters.py` (targeted deny overrides role-derived `canon.edit`), `test_api_characters_inventory.py` |
| E3 | `test_access_resolution.py` (revoked role, relationship, grant; deny overrides), `test_api_access_grants.py` (a revoked relationship loses access) |
| E4 | `test_control_assignment_resolution.py` (`a_whole_character_deny_suppresses_an_assigned_character`, `a_revoked_inactive_or_ended_assignment_confers_nothing`) |
| E5 | `test_character_reveal_delegation.py` (waits in both orders, ended membership), `test_character_denies_and_reveal_authority.py` |
| E6 | `test_character_public_tier.py` (whole deny; each audience revoked), `test_character_revelations_surfaces_http.py` |
| E7 | `test_r01_s4b_routes.py`: GM character-state routes, role lapse, revocation before and after the write, replay. It does not exercise a deny. |
| E8 | `test_controller_hit_points.py` C9, `test_controller_resources.py` RS6, `test_controller_items.py` EQ9, `test_controller_conditions.py` CD10 |
| E9 | `test_controller_hit_points_races.py`, `_resources_races.py`, `_items_races.py`, `_conditions_races.py` |
| E10 | `test_r01_s3_authoring_routes.py`, `test_r01_s4_operation_routes.py` (role lapse and revocation during a request) |
| E11 | `test_player_profile_api.py` (both denies, revoked role, raw allow grant) |
| E12 | `test_player_profile_copy_races.py`, `test_player_profile_controller_edit_races.py`, `test_player_profile_provenance_races.py` |
| E13 | `test_player_profile_controller_access.py` |
| E14 | `test_character_public_profile_grant_denies.py` |
| E15 | `test_character_public_profile_api.py`, `test_character_public_profile_concurrency.py`, `test_r01_s2_profile_routes.py` |
| E16 | `test_api_characters_inventory_only.py`. One test is named "for everyone but the GM" and asserts only a viewer; the GM case is E1. |
| E17 | `test_api_event_explanations.py` (`a_discover_only_or_denied_reader_sees_a_generic_build_change`) |

## 5. Limits

- The matrix classifies families, not every route. F-C22-018 lists the ten operations probed or read in source; F-C22-020 names aggregate routes of which only encounter creation and interaction actors were observed. Travel and event routes were not driven to a conclusive answer.
- Revocation and post-wait cells cite existing tests; they were not re-derived by new races.
- No cell is evidence of portal behavior.
