# Integrated SLD Annotation Suite — 2026-12-31

## Baseline and reconciliation
- Canonical engineering continuation: PR #2022, head `50c6e9a7c92248509872adc0260dee84a8b44207` after selective reconciliation of five intervening canonical commits.
- Integration branch: `workbench/sld-annotation-suite-consolidated-20261231` in the Madhuri fork.
- Consolidates the substantive source contributions from WB-105/#2192 (live measurement/nameplate projection), WB-106/#2193 (deterministic reflow), WB-107/#2194 (annotation profiles/category visibility), and WB-108/#2195 (engineering value formatting). Existing independent draft PRs remain open and unmerged; this integrated PR is the single combined review target.

## Delivered source scope
1. Live measurement projection: frequency, voltage, current, power and phase angle are projected only where configured channel identity and explicit source endpoint map to an SLD equipment node. Samples must be available, VALID, GOOD quality, and commissioning QUALIFIED or NOT_REQUIRED. Configured equipment type, timestamp domain and producer metadata are checked where present. No wall-clock freshness is guessed in the SLD layer.
2. Equipment nameplate projection: type-specific explicit rated attributes and non-derived rating/nameplate engineering parameters only. No operational value, study result or live sample is repurposed as a rating; missing fields remain absent.
3. Composition/read boundary: Application exposes its existing detached MeasurementChannelReadService. Primary and comparison SLD projections receive its configuration and channel read providers; no duplicate service or UI-to-Core access is introduced.
4. Engineering value formatting: grouped numeric presentation without unit conversion or source mutation. Nameplate and parameter values retain source-represented precision; declared units remain explicit. Live values no longer use fixed three-decimal rounding.
5. Reflow: deterministic renderer-only placement tries authored position then nearby candidates, keeps labels within viewport where possible, avoids equipment/wires/other labels, and preserves selectable terminal label drag-to-commit positions.
6. Profiles: Engineering, Operational, Study and Nameplate presets. Independent visibility state for authored, study, live measurement, nameplate and terminal categories. Default Engineering profile shows all categories.
7. Visual hierarchy and legend: study, live, nameplate and terminal labels receive distinct text colors; authored labels retain the default. A compact viewport-anchored annotation key can be shown/hidden and is cleaned up with renderer lifecycle.
8. Canvas controls: native header exposes density, profiles, independent category menu and legend toggle. Profile changes synchronize category check states; callbacks are explicitly disconnected during surface teardown.
9. Registers: Modification_Register.txt and WORKBENCH_FACILITY_REGISTER.md updated.

## Architecture and safety boundaries
- Core engineering values and Application read models are not mutated by annotation rendering.
- Projection remains renderer-neutral; renderer-only reflow and visibility are transient and do not persist diagram geometry.
- Measurement and nameplate overlays retain separate transient identity namespaces from authored and study annotations.
- No CT/PT/CVT ratio conversion, equipment rating inference, or assumption of integral transformer CT/PT/CVT is introduced.

## Verification status
- Remote source fetch-back completed for changed source/register files before PR creation.
- No tests, imports, compilation, CI/workflows, startup, runtime, GUI, screenshots, accessibility checks, numerical validation or engineer acceptance checks were run.
- Therefore this is an integrated source contribution, not a claim of runtime/engineering acceptance. The following remain acceptance items: UI layout and readability at supported viewport/zoom sizes, collision cases with dense multi-channel equipment, live-sample freshness/commissioning integration against actual providers, numerical/units validation, persistence non-regression and interactive profile/category/legend behaviour.

## WB-33 Power Flow overlay reconciliation
- Added current successful Power Flow bus voltage (kV where supplied, otherwise pu) and angle annotations.
- Added in-service branch/transformer from-terminal P (MW), Q (Mvar), current (kA), supplied rating (MVA) and loading percentage by exact equipment identity.
- Study-result overlays use the existing successful/current StudyResultReadModel gate and remain in the study category, separate from live measurement and nameplate categories.
- Missing/non-finite/unmatched/out-of-service values are omitted. The implementation uses from-terminal flow fields; explicit from/to directional presentation remains an engineering acceptance item.


## Freshness gate correction — trusted Application clock
- MeasurementChannelReadService now obtains time only through the owning MeasurementChannelService.trusted_time() authority and checks that the sample timestamp domain exactly matches the trusted domain.
- A missing trusted clock, missing sample timestamp, missing stale_after ceiling, mismatched clock domain, or future-dated sample projects as UNQUALIFIED. The SLD live overlay already requires VALID, so these cases are suppressed without failing bulk read-model enumeration.
- When the trusted clock and sample metadata are qualified, MeasurementChannel.validity(current_time=trusted_now) evaluates stale_after. STALE and all other non-VALID states remain hidden.
- No wall-clock fallback, clock-domain coercion, Core mutation, protection/control input, or new freshness authority is introduced.
- Verification remains source fetch-back/static inspection only; no tests, imports, compilation, CI, runtime, GUI, numerical or engineering acceptance checks were run.


## WB-36 — Power Flow evidence eligibility and terminal-direction correction
- The SLD Study overlay now requires `StudyResultReadModel.evidence_eligible is True` in addition to completed/current Power Flow status and numerical solver success. Results that are stale, discarded, case-provenance-ineligible or otherwise not evidence-eligible are suppressed before projection.
- Branch and transformer overlays now retain both explicit terminal quantities from the structured engineering result: P/Q/current at the from terminal and P/Q/current at the to terminal. The from/to bus identities are displayed with the values; signs are not normalized, reversed or reinterpreted.
- The converter's explicit MW, Mvar and kA values are consumed as supplied. Rating and loading remain explicit structured-result fields; no nameplate inference, unit conversion or recalculation is introduced.
- Source-level review confirms the immutable engineering branch/transformer result contracts expose both terminal values and bus IDs. Runtime, numerical sign-convention, units, GUI, dense-layout and acceptance verification remain pending.


## WB-37 — Dense annotation collision layout
- Integrated the larger candidate search on top of the WB-35/WB-36 renderer, preserving category visibility and annotation-legend synchronization.
- Candidate offsets use the rendered label footprint and include a bounded second ring in addition to the authored location and immediate neighbourhood. Each candidate is checked against visible non-owner equipment, wires, already placed annotations and viewport bounds, using the existing scale levels and priority order.
- Terminal-block selectable labels remain unshifted by automatic layout so drag-to-commit retains its authored-position contract. Failed placement resets the item to its authored base position before hiding it for the current presentation pass.
- This is renderer-only; no Core engineering state, Application read models, authored geometry or persisted diagram data is mutated.

## Updated baseline and verification
- Consolidated on the latest fetched PR #2022 continuation head `50c6e9a7c92248509872adc0260dee84a8b44207`. The 10 commits that advanced #2022 after the former #2199 base were inspected: the overlapping changes were confined to Modification_Register.txt and main.py, with main.py integrated selectively so the newer canonical lifecycle/shutdown changes are preserved. The facility register already contained the WB-35/WB-36 annotation record; only WB-37 was appended.
- The source and register changes were fetched back and inspected. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, numerical, accessibility or engineering acceptance checks were run.
