# Madhuri contribution integration register — 2027-01-01

Target: `SubhenduMishra29/GridForge`
Integration base: `balance/engineering-workbench-continuation-2026-12-25`
Staging branch: `integration/madhuri-contributions-2027-01-01`
Source repository: `madhuri196mishra-cpu/GridForge`

## Integration rule

Integrate compatible implementation into the canonical #2022 workbench continuation. Do not replace newer root files with old fork snapshots. Preserve Madhuri's original PRs/branches and author history. Treat each contribution as a source-level three-way reconciliation against the #2022 tree. Exclude tests, CI/workflows and runtime actions under the current source-only boundary. No PR is merged or closed by this register.

## Open contribution inventory and disposition

| Madhuri PR | Contribution | Initial disposition |
|---|---|---|
| #19 | Optional DWG export plugin foundation | Preserve as a separate feature tranche. Review plugin contract, SLD/Control snapshot adapters, symbol evidence, dependencies and host wiring. Do not activate production export until those gates are satisfied. |
| #231 | Root synchronization plus instrumentation/measurement-source, generator dynamics, transformer telemetry and engineer-journey modules | Major contribution set. Reconcile fork-only modules and shared Application/Core changes individually against #2022; never wholesale replace. |
| #232 | Protection CT phase-to-channel isolation, plus instrumentation/wiring/temperature/measurement lifecycle additions in its stacked branch | Preserve the CT phase isolation correction; reconcile the full measurement/instrumentation dependencies separately. PT/CVT phasor production and ANSI 67 pairing remain out of scope in the source PR. |
| #257 | DraftNetwork monotonic revision/snapshot fencing, stacked with instrumentation, measurement and dynamics work | Reconcile the DraftNetwork revision contract independently; separate inherited modules and test-only additions. |
| #262 | Nullable SLD symbol standard reference persistence | Focused source correction candidate in `ui/equipment/symbol/symbol_base.py`; round-trip test deferred. |
| #263 | Headless Application SLD history scope | Focused Application correction candidate; verify against current lifecycle/history authority before applying. |
| #264 | Optional transient telemetry read-model channels | Production read-model correction candidate; reconcile with current result schema. |
| #265 | Transient detached-network fixture contracts | Test-only; record for later test tranche, do not import now. |
| #266 | Canonical Core topology in transient study fixture | Test-only; record for later test tranche, do not import now. |
| #267 | Study comparison lifecycle fixtures | Test-only; record for later test tranche, do not import now. |
| #278 | Protection scenario measurement evidence and live/archive projection | Important Protection evidence contribution. Reconcile the five-file diff, retaining the distinction between validated snapshots presented to a relay and proof of causal reads. Do not replace the whole #1696-derived tree. |
| #281 | Upstream plugin lifecycle commits #1938/#1946 synchronized into fork | Compare against #2022; likely already represented upstream. Do not duplicate. |
| #282 | Canonical main synchronization plus Madhuri backlog register | Contains a fork synchronization proposal and traceability file; not product implementation to copy wholesale. Preserve the backlog register as evidence. |
| #283 | Reports workspace import correction | Inspect exact source diff; title/body and diff path count must agree before treating as a production correction. |
| #276–#277 | Backlog register creation/refresh | Traceability only; retain as source evidence, not product implementation. |

## Previously completed / closed contribution families

The fork's closed PR history includes earlier SLD lifecycle, routing/reconnection, clipboard, document history, project persistence, transient events/results, solver-provider, generator/motor dynamics, instrumentation, CT channel authoring, and UI audit corrections. Closed status on the fork does not prove integration into the current #2022 tree. Each family must be checked against the current target before declaring it integrated. Preserve the original commits and PR references.

## TCC / Protection Workbench reconciliation

Madhuri's current TCC UI-completion branch adds a provider selector and registered-provider curve projection to the existing Protection Coordination Study panel. It uses the Application-owned provider registry and adds SLD equipment identity to the coordination curve contract. It is not a separate workbench. Reconcile the UI and `TCCDeviceCurve` contract together; complete device-family selection, exact configuration identity, provider-boundary error handling and SLD-to-TCC selection synchronization remain review items. Protection Study grading remains authoritative.

## Required sequence

1. FETCH exact source PR head and base trees.
2. AUDIT path-level overlap and contract changes against this branch's #2022 base.
3. RECONCILE compatible changes without reverting newer root work.
4. CORRECT production source in focused groups; keep test-only work deferred.
5. CHECK source diffs, package exports, imports and register consistency by static inspection only.
6. FREEZE each accepted tranche with exact commit and PR references.

## Verification boundary

This register is an inventory and integration-control record only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or numerical checks were run. It does not claim that the listed contributions have been integrated or accepted.
