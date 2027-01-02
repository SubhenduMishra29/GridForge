# Contributor PR reconciliation — 2026-12-31

## Baseline and scan

- Canonical working branch: `balance/engineering-workbench-continuation-2026-12-25`, PR #2022 (open Draft).
- Initial repository scan observed 36 open PRs; refreshed scan observed 42 open PRs total, including #2022 and 41 other open contributions. The #2214 contributor inventory listed 33 additional PRs at its earlier refresh and is therefore a moving snapshot.
- All contributor PRs remain open Draft unless separately changed by their owners. No merge or close action was taken in this reconciliation.
- Source-only constraints remain active: no tests, imports, compilation, CI/workflows, startup, runtime, numerical or GUI checks.

## Reviewed and integrated / already present

### TCC and Protection workbench
- #2210 WB-114: integrated linked canonical Protection SLD canvas plus adjacent TCC chart, scenario-bound operating points, curve visibility, ANSI 51/51N filters, annotations, log-axis controls, navigation and provenance-checked CSV/HTML export.
- #2211: integrated accessible ANSI 51/51N settings editor through canonical Application command; Application TCC read model selects IEC TMS versus IEEE time_dial. The editor preserves separate per-standard dial values.
- #2212/#2213 WB-115: integrated immutable provider contract, multi-device coordination projection, breaker timing evidence model/service, Application handler/service registration, project activation/rollback and canonical project persistence.
- Corrected two issues during selective integration: broad exception swallowing during Study scenario retrieval was narrowed; TCC curve selection now single-selects both NODE and PROTECTION domains to avoid stale accumulated selections.
- Remaining: provider registry/curve acquisition, validated device-family implementations/operating bands, distinct equipment-to-relay identity mapping, active workbench composition and visual/engineering acceptance.

### Workbench lifecycle
- #2203: #2215's source reconciliation compares the candidate against refreshed #2022. Six key files are blob-identical; differing shared files are older than #2022. No unique code transplant was identified in inspected paths. Do not merge/cherry-pick the broad stale candidate wholesale.

### Transformer ANSI 87 / 87T
- #2158 A3.43–A3.46: current #2022 already contains the core association, adapter, approval, persistence, CT snapshot and readiness files at matching blob SHAs. The candidate bootstrap is an exact line-subsequence of current bootstrap; current Application includes both commissioning read projections, and Protection Inspector has the read-only 87T status projection. Current source includes newer WB-115 TCC additions on top.
- #2155–#2157: earlier overlapping approval/evidence slices; consolidated #2158 source is retained. Do not replay older versions over current files.
- #2148: integral/external/legacy-unqualified installation-mode metadata and fail-closed transformer evaluation gates are present. The older standalone `TransformerDifferentialWindingContract` was not ported because the canonical `TransformerDifferentialCTAssociation` model is richer (equipment incarnation, binding identity, CT identity/ratio/polarity/phase, P1/P2 and live topology evidence). The malformed `core/protection/__init__.py` export hunk was excluded.
- #2130–#2147: grouped source disposition completed against consolidated #2158. Fail-closed gates, association/topology, lifecycle/readiness, typed compensation/supervision evidence, adapter persistence, scheme fingerprint and CT snapshot are already present; #2131/#2134 are audit/contract checkpoints without a separate source transplant.

### SLD diagnostics, symbol transforms and geometry
- #2149: authoritative read-model semantic classification is present in `ui/canvas/sld_canvas_render_system.py`.
- #2150: actionable render diagnostic context is present in `main.py`.
- #2151: render-diagnostic provider binding and selected-equipment Inspector detail are present in `canvas_composition.py` and `default_panels.py`; a broad provider exception was narrowed to expected boundary exceptions.
- #2152: draft equipment mirror operations are present in `ui/canvas/graphics_view.py`.
- #2154: terminal-anchor geometry audit document is already present in the canonical branch.

## Source correction in this reconciliation

- `ui/panels/default_panels.py`: changed the Inspector render-diagnostics provider from `except Exception` to expected boundary exceptions (`AttributeError`, `RuntimeError`, `TypeError`, `ValueError`) and retained a visible diagnostic message.

## Remaining review queue

- Individually account for all #2130–#2147 staged 87T PRs, recording whether each unique contract is present, superseded or still missing.
- Review other remaining open contribution branches from the current GitHub inventory before declaring repository-wide reconciliation complete.
- Keep #2214/#2215 as source reconciliation/control evidence only; they do not replace code review or acceptance.
- Continue ETAP/57-image workbench visual comparison and source-only fixes until GUI acceptance is authorized.

## Status

PARTIAL / OPEN. WB-114/WB-115 TCC source, provider registry/source evidence, and Study plot binding are integrated. SLD diagnostic/mirroring and transformer 87T source are confirmed present. #2203 has no unique transplant in inspected paths. #2148 is selectively integrated with its older winding contract superseded. The newly observed #2216–#2221 contributions are dispositioned: #2216 duplicate core, #2217 superseded by #2219, #2218 tests-only deferred, #2219 integrated, #2220 superseded by #2221, #2221 integrated. Automatic plugin loading, real device-family providers, source publication validation, registry-to-UI selection, and engineering acceptance remain open. No PR merge/close, tests, imports, compilation, CI, startup, runtime, numerical or GUI acceptance is claimed.


## Transformer 87T staged chain follow-up — 2026-12-31

The earlier #2130–#2147 per-PR accounting task is now resolved at source level. Current #2022 contains the canonical fail-closed, association/topology, lifecycle/readiness, typed compensation/supervision, adapter evidence lifecycle, persistence/transaction, exact scheme fingerprint and CT snapshot components through the consolidated #2158 implementation. #2131/#2134 require no separate source transplant. The older #2155–#2157 approval/evidence branches are superseded by #2158. No older branch was replayed. Only engineering acceptance and deferred tests/GUI verification remain open.


## WB-116/WB-117 follow-up — refreshed open-PR scan

- Refreshed open PR count: 42 total, including #2022.
- #2216: core source duplicates WB-115 already integrated from #2212/#2213; test files deferred.
- #2217: superseded UI binding version; #2219 is the selected revision.
- #2218: tests-only; deferred under tests-later.
- #2219: integrated provider-derived ANSI 51/51N curves into the existing Protection Coordination Study plot, retaining exact project/Study binding and explicit breaker association. No new SLD canvas or grading authority.
- #2220: provider registry source superseded by #2221.
- #2221: integrated Application-owned provider registry and detailed TCCSourceEvidence contract onto current #2022; strengthened URI/evidence-ID validation.
- Remaining: actual plugin providers/manufacturer curves, automatic plugin lifecycle hooks, registry-driven UI provider selection, device-specific bands and acceptance.


## WB-118 follow-up — manufacturer TCC catalogue contract

- PR #2222 source is integrated into #2022 as immutable TCCManufacturerCurveProfile and exact-key TCCManufacturerCatalogue.
- Profiles require exact manufacturer/model/family/catalogue revision/characteristic identity, at least two increasing curve points, aligned one-to-one operating bands, and matching unique detailed source evidence.
- Exact lookup has no fuzzy fallback. Projection preserves points, operating bands and source evidence in TCCCharacteristicResult.
- Catalogue is frozen and publicly exported through core.protection.
- #2222 synthetic tests remain deferred under tests-later. No real manufacturer curves or values were invented. Source authenticity and catalogue ingestion remain open.
