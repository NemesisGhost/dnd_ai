# Test case grading rubric

Use this rubric to decide which tests to write, keep, combine, rewrite or retire.
Ask **what could break for a supported caller, and which assertion would catch
it?** Grade a family of cases together when they share the
same setup and failure mode. Split out a variant when it protects a different rule.

## What deserves coverage

1. **Unit behavior first.** Aim for 100% unit coverage of application logic that can run in isolation. For the Python server, measure the share of executable lines in that scope reached by the unit suite alone. Include modules the suite never imports. Review missed lines and decision branches alongside the assertions. For each rule, check an observable result, state change or refusal that would be wrong if the rule broke. Several branches can be covered by one table of inputs and expected results. Record any exclusion with its reason and identify the integration test for behavior that needs a real boundary. Use the percentage to locate gaps.
2. **Integration where a real boundary matters.** Use PostgreSQL for constraints, transaction rollback, idempotency under contention and other guarantees that depend on database behavior. Use the real request path when the claim depends on routing or authorization wiring. Keep required positive and negative constraint cases. Reuse unit coverage for input variations that all follow the same wiring. [Repository test layers and conventions](../DEVELOPMENT.md#6-testing)
3. **Representative flows.** Choose a supported user goal, exercise the handoffs that could fail, and assert the outcome visible to the user. For example, a GM records a revelation and the intended player can see it when they reopen the campaign. Add a refusal or recovery flow when it protects a distinct outcome, such as another player gaining access to private content. Stop adding variants once the next case exercises the same handoffs and would catch the same failure.
4. **Edge cases and performance.** Include a boundary value that changes a rule, a documented performance target, or a regression with a credible path back into the app. For a performance case, identify the workload, the threshold or observed regression, and the consequence for the caller. Leave speculative schedules, unsupported input combinations and marginal speedups out of the routine suite unless there is a concrete contract or failure to protect. [Project coverage targets](../DEVELOPMENT.md#111-coverage-targets)

## Score the proposed coverage

Score the behavior against current supported use, then score what this case adds
over the tests that would remain. For a proposed rewrite, label the score as
applying to the replacement and identify the gap in the current test.
The issue rubric supplies the basis for judging
exposure and consequence, including the value of real campaign data. A test score
sets a coverage priority. A demonstrated defect gets its own severity assessment.
[Issue grading rubric](grading.md)

| Factor | Points | How to assign them |
|---|---:|---|
| Exposure | 0–3 | **0** no supported caller or promised invariant. **1** rare but credible timing, configuration or operator action. **2** ordinary use of one feature. **3** common workflow, shared operation or routinely crossed trust boundary. Name the trigger. |
| Consequence if broken | 0–3 | **0** no observable consequence. **1** minor incorrect result or easy recovery. **2** blocked workflow, meaningful rework or persistent incorrect state. **3** unauthorized access, loss or corruption of valuable data, or broad unavailability. Count only the effect the assertion could detect. |
| Additional evidence | 0–4 | **0** same failure already caught at an adequate layer. **1** another example of an already exercised rule with little added confidence. **2** distinct supported input class or decision outcome. **3** first direct check of a rule or a known regression. **4** uniquely proves a required interaction or invariant that simpler checks could all miss. Identify the closest existing check and the difference. |

| Total | Default decision |
|---:|---|
| 8–10 | Prioritize. Keep or add the smallest reliable check that proves the claim. |
| 5–7 | Cover at the cheapest adequate layer. Fold a distinct input or outcome into an existing test when practical. |
| 1–4 | Prefer an existing check. Add a separate case only for a named unit gap, requirement or concrete regression it would catch. |
| 0 | Omit a proposal with no claim. An existing case is a retirement candidate. |

Apply two rules before acting on the total. **Zero additional evidence** makes a
case a consolidation or retirement candidate even for a critical workflow. Name
the surviving assertion. **An uncovered unit rule or explicit acceptance
obligation** still needs coverage at the appropriate layer even when exposure
is low. A fragile test that provides the only evidence for that obligation is a
rewrite candidate. Coverage reductions require the owner authorization specified
in the [Phase 15 verification policy](../DEVELOPMENT.md#113-phase-15-verification).

## Judge the implementation separately

Record the cost that affects the decision. Use measured time when available and
account for setup or teardown multiplied by the number of cases, intermittent
failures, and maintenance across equivalent fixtures. Parameterizing a test can
reduce maintenance while still running the expensive fixture for every input.
Prefer moving equivalent cases to the unit layer when one boundary test can
preserve the integration evidence.

For a race, name the actors, the ordering the test must establish, and the result
that would reveal a broken implementation. Coordinate on an observable event
such as the intended request waiting on the held row. Release the blocker,
observe that request finish, and verify the response and committed effects from
an independent read. A sleep followed by a refusal can pass after an early
refusal that never exercised the race. [Caller expiry investigation](caller-expiry-lock-wait-investigation.md)

A harness deadline bounds how long to wait for progress. On expiry, retain the
first failure and capture which stage, worker or database session was stuck
before bounded cleanup of run-owned resources. Attribute a stall to garbage
collection only when timing evidence supports it. Grade a proposed forced
collection or longer timeout by the failure it addresses, its cost across the
affected cases, and whether the test still proves the required ordering.
Treat a passing rerun as separate evidence. Apply the project's existing
rerun and quarantine policy. [Phase 15 verification](../DEVELOPMENT.md#113-phase-15-verification)

## Worked decisions

| Candidate | Exposure + consequence + evidence | Disposition |
|---|---|---|
| First unit assertion for a rules modifier at the threshold where its result changes | 2 + 1 + 3 = 6 | Add the values immediately below and at the threshold to the unit table. A shifted comparison must fail one assertion. |
| Another database-backed input for that modifier after unit coverage and one wiring check | 2 + 1 + 0 = 3 | Consolidate if the surviving wiring check uses the same path and the unit table still catches the wrong result. |
| First scenario showing a GM's revelation reaches the intended player's campaign view | 2 + 2 + 4 = 8 | Keep one representative journey if the write and read checks could pass separately while the handoff failed. |
| Caller authority expires while the original request waits for a lock | 1 + 3 + 4 = 8 | Keep the real race. Rewrite a sleep-based version around the observed wait and assert the specific refusal and absence of protected writes. |

For a review note, one line per decision usually suffices. Give the test or
family, the behavior and layer, the three scores, and the action with its reason.
For a merge or retirement, identify what still covers the claim. For a rewrite,
identify the observation the replacement must preserve.
