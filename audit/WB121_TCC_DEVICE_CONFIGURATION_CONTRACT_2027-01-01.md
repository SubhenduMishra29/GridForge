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

## Persistence and lifecycle integration added

The continuation branch now also includes:

- Canonical `.gridforge/project.json` field `tcc_configuration`, represented by the typed `TCCProjectConfiguration` aggregate.
- Project schema advanced from 13 to 14 with an explicit 13→14 migration that creates an empty, project-scoped TCC configuration for existing packages.
- Strict canonical-field validation and project-identity validation on load/save.
- Typed load/save round-trip and project clone/fork identity rebinding through the existing canonical persistence service.
- Application-owned `TCCDeviceConfigurationService`, which installs the candidate project's immutable configuration during the existing project activation transaction and restores the prior configuration during rollback.
- Transaction-journalled aggregate replacement boundary with exact project/activation-generation fencing, identity-stable configuration revisions, exactly-one revision advancement for changed records, and revocation-only removal policy.
- ProjectLifecycleService snapshot-provider support: save captures a project/generation-fenced immutable TCC snapshot, passes it to the canonical saver, and revalidates the same snapshot after I/O before accepting the save baseline.
- Bootstrap save/activation wiring. The existing `TCCProviderRegistry` remains the only provider-discovery authority.

The WB-122 command tranche now adds immutable Application commands and registered handlers for draft create/update, commission and revoke. The service enforces exact project/activation fencing, stable configuration identity, revision compare-and-swap and transaction-journalled undo. Commission/revoke require a provider-issued organisational authorization bound to the exact configuration fingerprint, project generation and evidence revision. Commissioning additionally checks the existing Application TCC provider registry for exact provider ID/version/plugin/family and requires an explicit Core equipment/Protection association validator. No default or UI-derived association is trusted; when the validator is not supplied, commissioning fails closed. This is a substantial command/workflow foundation, not yet end-to-end commissioning acceptance.

## Remaining work

1. Complete the canonical Core equipment and Protection-function association validator and bind it to the TCC commissioning command. Bootstrap intentionally fails closed until this adapter is configured; the current configuration record still needs an explicit Protection-function identity contract.
2. Add the commissioned-configuration calculation boundary: revalidate exact provider ID/version/plugin/family and configuration revision immediately before calculation, and reject draft/revoked/stale configurations.
3. Connect provider requests to Protection Study and breaker timing evidence using exact project/activation/revision scope.
4. Add UI editor/read projection and SLD↔TCC synchronization without UI→Core mutation or duplicate identity authority; reconcile the existing PR #2225 UI contribution rather than duplicating it.
5. Add lifecycle integration tests for activation failure/rollback and save-time configuration changes, then run the agreed verification suite.

## Verification boundary

Focused tests were authored for contract validation, service activation fencing, transaction-journalled replacement/undo, revision monotonicity, revocation retention, canonical persistence round-trip, cross-project rejection, schema migration and clone identity rebinding. Tests were not executed. No imports, compilation, lint/type checks, CI, runtime, project save/reopen, undo/redo, GUI, numerical or engineering acceptance checks were run. Source fetch-back is the only verification claimed.


## WB-122 — transactional TCC configuration lifecycle commands (2027-01-01)

- Added `core/application/commands/tcc_device_configuration_commands.py` with immutable create, update, commission and revoke commands. Every command carries exact project ID and activation generation; update/commission/revoke carry expected configuration revision.
- Added `core/application/tcc_device_configuration_handlers.py` and registered it through the existing Application extension-handler factory so handlers are rebuilt for each project runtime.
- Extended `TCCDeviceConfigurationService` with create/update/commission/revoke operations using the existing aggregate replacement boundary and transaction undo journal.
- Commissioning checks the existing Application-owned `TCCProviderRegistry` for exact provider ID, semantic version, plugin owner, availability and family. It requires a trusted organisational authorization bound to a SHA-256 fingerprint of the exact configuration, project generation and revision.
- Revocation requires a separate trusted authorization and explicit reason; commissioning and revocation records retain the provider authorization identity.
- Bootstrap currently requires an explicit `application.tcc_configuration_association_validator` adapter for Core equipment/Protection-function association. If absent or inconclusive, commissioning is denied. This is intentional fail-closed behavior; the canonical adapter remains outstanding.
- Added `tests/core/application/test_tcc_device_configuration_lifecycle_commands.py`. Tests were authored but not executed.
- No UI editor, commissioned-only provider calculation boundary, SLD↔TCC interaction or Protection Study/breaker timing evidence integration is claimed complete.
- Verification: GitHub source fetch-back only; no tests, imports, compilation, lint/type checks, CI, runtime or GUI checks were run.
