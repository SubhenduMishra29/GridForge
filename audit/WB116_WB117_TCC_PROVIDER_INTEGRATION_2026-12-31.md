# WB-116 / WB-117 TCC provider registry and source evidence integration — 2026-12-31

## Selected contributions

- #2216 core implementation duplicates WB-115 source already integrated from #2212/#2213. Its three test files remain deferred.
- #2217 is an earlier UI provider-binding branch; #2219 is selected as the later reconciled UI contribution.
- #2218 is tests-only and remains deferred under tests-later.
- #2220 registry implementation is superseded by #2221.
- #2221 carries the registry forward and adds detailed manufacturer/source evidence; this is the selected registry contribution.

## Integrated provider registry

- core/application/tcc_provider_registry.py: thread-safe Application-owned registry; explicit plugin registration, descriptor/version/family validation, deterministic fail-closed family resolution, provider result identity/version validation, plugin-scoped discovery and owner-checked unregister.
- core/application/application.py: registry composed into Application and exposed through tcc_provider_registry.
- core/application/__init__.py: public registry API exports.
- core/protection/tcc_provider_contract.py: immutable TCCSourceEvidence with manufacturer, equipment model, document title/revision, page reference, curve reference and optional source URI; detailed records are attached to TCCCharacteristicResult while preserving legacy evidence IDs.
- core/protection/__init__.py: public source evidence and provider contract exports.
- Additional validation: source URI must be an absolute HTTP(S) URI with authority and no embedded credentials; evidence ID lists and detailed evidence records must be unique and consistent; provider filters are normalized and provider IDs validated.

## Integrated UI provider binding

- ui/protection/protection_engineering_panels.py: the existing ProtectionCoordinationStudyPanel obtains the Application TCC coordination service, adapts canonical IEC/IEEE ANSI 51/51N read models into immutable characteristic curves, binds explicit breaker action-target IDs only, requests snapshots for current/completed/evidence-eligible Protection Studies, checks exact project/Study identity, overlays provider curves on the existing Study coordination plot and surfaces refusal/evidence diagnostics.
- This extends the existing Study results plot. It does not add a new SLD canvas or a second Protection workbench. The primary TCC analysis pane remains the linked view beside the canonical SLD canvas.
- Study grading and operating-point grades remain owned by the authoritative Protection Study results. UI does not calculate curves, infer CT scaling, invent operating bands or infer breaker associations.
- Study-result read failures now retain visible diagnostics and catch only expected boundary exceptions.

## Remaining gaps

- Registry is an explicit lifecycle API; automatic plugin loading/unloading and provider preference persistence are not yet wired into PluginManager.
- No actual manufacturer-backed provider implementations are registered. Fuse, breaker/trip-unit, recloser, motor and transformer device-family curves remain unavailable until verified manufacturer/standard publications and plugin-owned physics are supplied.
- TCCSourceEvidence is traceability metadata, not authenticity verification, independent commissioning or approval.
- Registry-driven provider selection in the central TCC pane, source-evidence display, device-specific tolerance bands and SLD↔TCC cross-highlighting remain open.
- Tests from #2216/#2218/#2220/#2221 were not copied or run under tests-later. No imports, compilation, CI, runtime, numerical or GUI checks were performed.

## Status

PARTIAL / OPEN. Application registry, source-evidence contract and Study plot provider binding are integrated into #2022. Automatic plugin lifecycle, real provider implementations, manufacturer data verification, device-family bands, UI provider selection and engineering acceptance remain outstanding. Source PRs remain open Draft; no merge/close action was taken.


## WB-118 manufacturer catalogue follow-up

The immutable exact-key manufacturer TCC catalogue contract from #2222 is integrated. It binds profile identity to manufacturer, model, device family, catalogue revision and characteristic; requires aligned operating bands and matching unique source evidence; and projects exact samples/bands/evidence into provider results. Real manufacturer source verification, catalogue ingestion, family provider implementations and UI evidence/band display remain open. Tests remain deferred.
