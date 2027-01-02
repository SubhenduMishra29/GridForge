# WB-115 TCC core selective integration — 2026-12-31

## Source contribution and baseline

- Source contributions reviewed: Madhuri PR #2212 (WB-115 coordination + lifecycle/persistence changes) and PR #2213 (reconciled core-only slice).
- Canonical target: #2022 branch `balance/engineering-workbench-continuation-2026-12-25`.
- The contributor PRs were created against earlier #2022 base SHAs. Their shared `bootstrap.py` and `project_persistence.py` were not copied wholesale. Only the TCC-specific changes were applied to the current continuation versions.

## Integrated source

- `core/protection/tcc_provider_contract.py`: immutable, validated provider request/result contracts, typed device family, curve points and operating bands, source evidence identity and provider protocol. No coefficients or provider calculations are invented.
- `core/application/tcc_coordination.py`: Application-owned immutable multi-device TCC projection bound to the exact Protection Study, project, model revision and topology revision; projects existing Protection coordination grades and reports incomplete dependency/timing evidence.
- `core/application/breaker_timing_commissioning.py`: project-scoped measured breaker timing evidence with instrument/calibration provenance, recorded acceptance limits, explicit review disposition, compare-and-swap register, command handler and command-producing service.
- `core/application/bootstrap.py`: registers the breaker timing evidence manager, handler factory, service and TCC coordination service; project activation installs candidate evidence and rollback restores the prior evidence snapshot; save passes the active evidence records.
- `core/persistence/project_persistence.py`: typed LoadedProject field, strict project-scoped load, deterministic save serialization, duplicate identity checks, project ownership validation and canonical field allowlist.

## Engineering boundaries retained

- Existing Protection Study coordination grades remain authoritative for CTI/operating-time results. The TCC projection does not introduce relay arithmetic or breaker operation.
- Configured breaker clearing time is not treated as measured commissioning evidence. Only an explicitly accepted trip-to-full-clearing observation satisfies the evidence diagnostic.
- Provider curves must be supplied by a validated provider; this integration does not fabricate curves or default settings.
- Core/Application own engineering contracts and state; UI remains a projection/interaction layer.

## Not integrated / outstanding

- PR #2210's TCC UI/workspace and PR #2211's editable IEC/IEEE settings remain open for separate reconciliation against this provider contract. Do not create a second independent SLD canvas or duplicate curve/provider authority.
- Provider registry/acquisition and active-workbench UI binding remain outstanding.
- Contributor test files were not copied because the current instruction is tests later. Add/run focused tests when authorized.
- No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, numerical or GUI verification were performed.

## Source fetch-back

- `core/application/breaker_timing_commissioning.py` SHA: `a6e6d97c8354c0472f5680c2d03ed98817ab8238`.
- `core/application/tcc_coordination.py` SHA: `87db8838d9eafd9dd700b35a1fc13beb42e4a2ee`.
- `core/protection/tcc_provider_contract.py` SHA: `a05ac224d067d6b94b6bb669c4f9734f600ae331`.
- Updated Application composition and persistence files were fetched back from the target branch after writes.

## Status

PARTIAL / OPEN. WB-115 core, Application lifecycle and persistence source are integrated into the #2022 working branch. TCC provider registry, UI integration, visual acceptance and verification remain open. Source PRs remain open Draft; no PR merge/close action was taken.


### WB-116/WB-117 follow-up — 2026-12-31

The Application-owned provider registry, public API exports and detailed TCCSourceEvidence contract are now integrated from #2221. The existing Protection Coordination Study plot is also bound to the Application TCC coordination service for current, completed, evidence-eligible Protection Studies; it adapts canonical IEC/IEEE 51/51N read models into immutable curves and requires explicit breaker action-target identity. No provider physics, manufacturer curves or operating bands are fabricated. Automatic plugin loading, concrete provider implementations, registry-driven UI selection and SLD↔TCC cross-highlighting remain open. #2216 duplicate core; #2217 superseded by #2219; #2218 tests-only deferred; #2220 superseded by #2221.
