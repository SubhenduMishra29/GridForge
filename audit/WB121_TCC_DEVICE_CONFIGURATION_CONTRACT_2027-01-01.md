# WB-121 — provenance-aware TCC device configuration contract

Date: 2027-01-01

## Baseline and reconciliation

- Refreshed canonical PR #2022 immediately before this batch.
- Continuation branch: `balance/engineering-workbench-continuation-2026-12-25`.
- Exact baseline head: `b035007045f4e63f56934d184a832911bb158562`.
- PR #2228 (WB-120 equipment read contract) and PR #2227 (WB-119 manufacturer catalogue provider) remain separate open drafts; neither is treated as integrated.
- PR #2225 remains the existing provider-selection / tolerance-band / SLD-selection UI contribution. It was not duplicated.
- Earlier WB-115 breaker-timing and coordination work remains in open drafts #2212/#2216; it was not copied into this contract tranche.

## Implemented

- Added `core/protection/tcc_device_configuration.py` with immutable, typed project-scoped TCC device configuration records.
- Configuration identity is explicit: project, canonical equipment ID, device family, configuration revision, provider ID/version/plugin owner, manufacturer/model, characteristic ID and catalogue revision.
- Input values retain exact units and explicit source classification: engineer-entered, manufacturer publication, standard publication or commissioning test.
- Non-engineer input values must reference evidence records in the same configuration. Engineer-entered values cannot be relabelled as manufacturer evidence.
- Evidence records preserve document title/revision, page, curve/locator and optional credential-free HTTP(S) source URI.
- Commissioned status requires an explicit commissioning engineer, commissioning-record identity and source/test evidence. Draft values are not silently promoted.
- Project aggregate rejects cross-project records and duplicate configuration IDs or equipment/family associations.
- Added public exports in `core/protection/__init__.py`.
- Added focused tests in `tests/core/protection/test_tcc_device_configuration.py`.

## Explicit integration boundary

This is a typed contract tranche, **not yet a persisted or executable TCC commissioning workflow**.

The refreshed #2022 baseline's canonical persistence authority is `core/persistence/project_persistence.py` and its lifecycle integration is composed in `core/application/bootstrap.py` / `core/application/project_lifecycle.py`. The project package currently has explicit typed fields for protection configuration, breaker timing evidence and related records, but no TCC device configuration field or lifecycle snapshot provider. Adding only a JSON field would be unsafe: load, strict canonical-field validation, migration defaults, save snapshots, activation/rollback, clone/fork project identity rebinding, and Application command/revision semantics must be changed together.

The existing `TCCProviderRegistry` remains the sole Application provider-discovery authority. This contract does not create a second registry, invoke a provider, infer device family from generic equipment attributes, or claim that a provider is currently installed. Provider identity/version/family must be revalidated against that registry at execution time.

The contract also does not claim authenticated manufacturer documents or authorised commissioning identities. Evidence authenticity and engineer authorisation require the existing organisational trust/commissioning boundary, not strings supplied by the UI.

## Remaining work

1. Add typed TCC project state to canonical `.gridforge/project.json` persistence with schema-safe defaulting, strict validation, and clone/fork identity handling.
2. Integrate TCC state into ProjectLifecycleService snapshot capture, project activation, rollback and save-race fencing.
3. Add Application-owned transactional create/update/commission/revoke commands and undo/redo with configuration-revision compare-and-swap.
4. Resolve exact canonical equipment identity and validate family against the actual Core equipment / Protection association; never infer by labels.
5. Revalidate provider ID, version, plugin owner and family against the existing TCCProviderRegistry immediately before calculation.
6. Connect provider requests to only commissioned, provenance-qualified configuration and exact project/activation/revision scope.
7. Add UI editor/read projection and SLD↔TCC synchronization without UI→Core mutation or duplicate identity authority.

## Verification boundary

Tests were authored but not executed. No imports, compilation, lint/type checks, CI, runtime, project save/reopen, undo/redo, GUI, numerical or engineering acceptance checks were run. Source fetch-back is the only verification claimed.
