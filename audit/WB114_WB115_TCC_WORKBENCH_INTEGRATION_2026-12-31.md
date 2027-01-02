# WB-114 / WB-115 TCC workbench and settings integration — 2026-12-31

## Contribution sources

- PR #2210 — integrated TCC Protection Coordination Workbench (Madhuri).
- PR #2211 — editable IEC/IEEE characteristic settings (Subhendu).
- PR #2212 — WB-115 multi-device coordination projection, breaker timing evidence, Application lifecycle and persistence (Madhuri).
- PR #2213 — reconciled WB-115 core-only slice (Madhuri).
- Target: PR #2022 continuation branch `balance/engineering-workbench-continuation-2026-12-25`.

The UI/settings source branches and WB-115 core branches were created against earlier #2022 base commits. Source files were compared with the corresponding baseline files; shared files were patched selectively against the current continuation branch. No whole-branch merge or wholesale shared-file replacement was used.

## WB-114 UI integration

- `ui/protection/protection_workspace.py`: the canonical Protection SLD canvas and TCC chart are placed in one resizable horizontal splitter. This does not create another SLD graphics canvas; the TCC pane is an analysis projection beside the existing canonical canvas.
- `ui/protection/protection_engineering_panels.py`: integrated Protection Study scenario selection, current-activation/project qualification, study-supplied operating points, independent ANSI 51/51N filters, per-curve visibility, pickup/study annotations, logarithmic grid, fit/zoom/pan, sample CSV and provenance-bearing HTML report export.
- Linked selection updates canonical NODE and PROTECTION domains. The contribution's append-to-selection behavior was corrected to single-select in both domains so stale relay selections do not accumulate.
- The contribution's broad `except Exception` around Study result retrieval was narrowed to expected boundary exceptions and an actionable diagnostic is retained for the panel status.

## WB-115 domain and persistence integration

- `core/protection/tcc_provider_contract.py`: immutable provider request/result data contracts and provider protocol. No provider equations, coefficients or unsupported curves are fabricated.
- `core/application/tcc_coordination.py`: immutable multi-device TCC snapshot bound to exact Protection Study/project/model/topology revisions; uses authoritative Protection coordination grades and typed breaker timing evidence.
- `core/application/breaker_timing_commissioning.py`: measured breaker timing evidence with breaker/project identity, instrument/calibration provenance, recorded acceptance interval, operator/reviewer disposition, transactional command service and compare-and-swap register.
- `core/application/bootstrap.py`: Application-owned service/handler registration, project activation installation and rollback compensation; active evidence passed to project save.
- `core/persistence/project_persistence.py`: typed load field, project-scoped strict deserialization, duplicate identity checks, deterministic serialization, save validation and canonical allowlist.

## WB-115 settings integration

- `ui/protection/tcc_settings_dialog.py`: accessible ANSI 51/51N editor for pickup, IEC 60255 / IEEE C37.112 curve family and TMS/time dial.
- `ui/protection/protection_engineering_panels.py`: selected configured function selector and edit entry point.
- `core/application/application.py`: Application TCC read model selects IEC TMS or IEEE time_dial by curve standard, with legacy fallback.
- The dialog retains IEC TMS and IEEE time dial independently when switching standards; it no longer overwrites both with one value. CT scaling/current basis remains owned by commissioned measurement-binding provenance.

## Remaining gaps and constraints

- No validated provider implementations/manufacturer data are supplied for fuse, breaker/trip-unit, recloser, motor or transformer-specific characteristic families; these remain unavailable rather than approximated. TCCSourceEvidence records publication references but does not authenticate them.
- Provider operating bands/tolerance envelopes and device-specific long-/short-time, instantaneous and high-set overlays remain incomplete.
- Distinct SLD equipment-to-relay identity mapping remains required where canonical IDs differ; the UI does not infer associations.
- Application-owned TCC provider registry and source-evidence contract are now integrated. Automatic plugin loading, concrete provider curve acquisition and registry-driven UI provider selection remain open.
- Compare against ETAP and all 57 reference images; visual, high-DPI, GUI and engineering acceptance remain open.
- Tests were not copied or run under the tests-later restriction. No imports, compilation, CI/workflows, startup, runtime, numerical or GUI checks were performed.

## Fetch-back and status

Source files were fetched back from the target branch after writes. PR #2022 remains open Draft. PRs #2210–#2213 remain open Draft; no merge or close action was taken. One settings-dialog file was initially created on the default branch by omitting the branch argument; it was immediately deleted from that branch and then created on the #2022 continuation branch. The file is present only on the continuation branch; the create/delete commits remain in main's history.

**Status: PARTIAL / OPEN.** WB-114 UI and WB-115 core/Application/persistence plus first settings-authoring slice are integrated in source. Device-family coverage, provider acquisition, complete TCC acceptance and verification remain outstanding.


### WB-116/WB-117 follow-up — 2026-12-31

- Added Application-owned provider registry and public API from #2221, with explicit registration, deterministic family resolution, provider identity/version checks and owner-checked unregister.
- Added immutable TCCSourceEvidence to TCCCharacteristicResult; source URI validation requires absolute HTTP(S) authority and rejects embedded credentials; evidence IDs are unique.
- Integrated #2219 Study-specific provider-curve overlay into the existing Coordination Study plot. It is an extension of the existing Study view, not a second SLD canvas or grading engine.
- #2216 core duplicates existing WB-115 source; #2217 superseded by #2219; #2218 tests-only deferred; #2220 superseded by #2221.


### WB-118 follow-up — manufacturer catalogue contract

Added immutable exact-key manufacturer TCC profile/catalogue contract and public Core exports. Profiles require matching manufacturer/model source evidence, catalogue revision and device family, increasing curve points, and aligned operating bands. The contract does not supply real manufacturer data. Rendering source references/bands and real catalogue ingestion remain open.


### WB-114 settings retention correction — 2026-12-31

A source re-check found that the first editor version wrote the same dial value to both `TMS` and `time_dial`, despite the earlier integration note describing independent retention. The dialog now retains the outgoing value when switching IEC/IEEE standards, restores the incoming standard's own value, and persists `TMS` and `time_dial` independently through the existing Application update command. Legacy one-key configurations remain readable through the existing fallback. This correction does not alter CT ratio/current-basis provenance. Source fetch-back only; no tests, imports, compilation, CI, startup, runtime, GUI or numerical checks. WB-114 remains partial pending device-family curves, SLD synchronization, coordination grading, breaker timing and report/export acceptance.


### WB-114 follow-up — per-standard curve-family retention — 2026-12-31

The settings editor now retains both the IEC and IEEE dial values and the selected curve family for each standard while switching between standards. Only the active standard's curve family is persisted with the selected standard; each standard's dial remains under its own setting key. This prevents an IEC family selection from being lost when previewing IEEE families and switching back before saving. The earlier WB-114 note about dial retention is now extended to include in-dialog curve-family retention. Source fetch-back only; acceptance remains pending.


### WB-119 — Protection TCC selection callback teardown — 2026-12-31

ProtectionTCCPanel now retains the exact borrowed SelectionManager signal object and callback identity. Its dispose() disconnects only this panel's callback, keeps the disposed-state fence, and releases Application/SelectionManager references only after the disconnect step completes or Qt confirms that the sender/connection is already gone. Unexpected failures propagate into ProtectionWorkspace's existing retryable disposal queue. This preserves the single shared SelectionManager and avoids blanket subscriber removal. Source-only; runtime/event-loop acceptance remains pending.


### WB-119 follow-up — Protection Explorer and Inspector ownership

ProtectionExplorer and ProtectionInspector now retain the exact borrowed SelectionManager signal object and callback identity, disconnect only their own subscriptions, and retain references if an unexpected disconnect failure must be retried by ProtectionWorkspace. Inspector refresh and mutating/navigation entry points are fenced after disposal. No shared selection manager or Application event bus is cleared. Source fetch-back only; runtime/event-loop acceptance remains pending.


### WB-119 follow-up — Protection canvas selection callback ownership — 2027-01-01

ProtectionGraphicsSurface now retains the exact SelectionManager and scene selectionChanged signal objects, disconnects only the callback identities it owns, and retains the signal/manager references when unexpected disconnect failures require retry. Canvas refresh and both selection directions reject post-disposal work. ProtectionWorkspace public refresh/tool activation/diagnostic and measurement-binding navigation/instrumentation binding are fenced after disposal. Remaining child widgets and runtime/event-loop acceptance are not claimed.


### WB-119 follow-up — Protection Status and Diagnostics — 2027-01-01

ProtectionStatusPanel now defers SelectionManager callback acquisition until ProtectionWorkspace.subscribe() and retains exact callback/signal identity for retryable cleanup. ProtectionDiagnosticsPanel now disconnects its owned item-click/activation callbacks, releases shared diagnostic sink/router references and fences post-disposal navigation. Source fetch-back only; acceptance pending.


### WB-119 follow-up — Protection binding and coordination panel — 2027-01-01

ProtectionMeasurementBindingEditor now rejects post-disposal refresh/selection/create/commissioning callbacks, clears project-scoped caches and releases its borrowed Application reference. ProtectionCoordinationStudyPanel now rejects stale refresh and study-marker updates after disposal and releases Application. ProtectionWorkspace owns both as retryable cleanup operations. Source-only; runtime acceptance remains pending.

### WB-115 — Application provider discovery surface — 2027-01-01

The existing branch already includes the Application-owned TCC provider registry and manufacturer evidence/catalogue contracts. The existing ProtectionTCCPanel now surfaces registered provider descriptors in the linked SLD/TCC workspace. Provider calculation is deliberately gated until exact SLD equipment identity, configuration revision and validated family-specific inputs are available. No second TCC panel, provider registry or grading authority was introduced. Source-only; runtime and numerical acceptance remain pending.

### WB-115 — Provider registry and catalogue source reconciliation — 2027-01-01

The current continuation branch already contains the Application-owned TCC provider registry and public exports, source-evidence and operating-band contracts, manufacturer catalogue, and TCC settings authoring path. These overlapping contributions were verified in place rather than copied again. The existing linked ProtectionTCCPanel now surfaces registered provider descriptors and availability. Exact SLD device identity/configuration/input binding and provider curve/evidence/tolerance rendering remain open.
