# Transformer Equipment-Integrated Monitoring and Protection Reconciliation — 2026-12-30

## Direction

The temperature-only development track is superseded as the product direction. GridForge V2 must represent monitoring and protection as functions associated with canonical electrical equipment, using existing Core, Measurement, Control, Protection, Application and Study ownership. Do not create a parallel process-instrumentation subsystem or a second equipment/network authority.

The power-transformer example is a discovery case, not a universal equipment template. OTD and WTD are relevant where the manufacturer's design provides them. BTD is equipment-dependent and must not be assumed to exist on every transformer. Buchholz, pressure/gas, oil-level and other functions require explicit device/function semantics and manufacturer/project applicability.

## Source baseline

Repository: `SubhenduMishra29/GridForge`
Working branch: `balance/engineering-workbench-continuation-2026-12-25`
Canonical continuation: PR #2022, open/Draft/unmerged.
Latest source reviewed from the branch at this checkpoint; no merge into main is implied.

## Existing canonical capabilities

| Domain | Existing source | Finding |
|---|---|---|
| Transformer Core | `core/model/transformer.py` | Canonical transformer electrical model already owns ratings, winding/terminal, impedance, grounding and zero-sequence engineering data. Do not add sensor objects or protection algorithms to Transformer. |
| Physical monitoring records | `core/model/temperature_instrument.py` | BTD/OTD/WTD service records, sensor technology, interfaces, receiver input, calibration, physical terminals and alarm/trip bindings already exist. They are currently held in a temperature-specific inventory. |
| Monitoring projection | `core/application/temperature_instrument_projection.py`, `core/application/read_models.py` | Per-instrument read model already joins Core sensor identity, terminals, physical continuity, calibration, MeasurementChannel, acquisition and consumer evidence. |
| Physical wiring | `core/application/services/instrumentation_wiring_service.py` and `core/model/instrument_wiring.py` | Existing physical wiring authority remains separate from logical signal/consumer associations. Preserve it. |
| Measurement | `core/measurement`, `core/application/measurement_channel_qualification.py` | MeasurementChannel is the signal authority. Instrument-backed sources are fail-closed for Control until qualification; generic channels remain separate. |
| Protection | `core/model/relay.py`, `core/protection/protection_element.py`, `core/protection/project_configuration.py`, `core/application/services/protection_configuration_service.py` | Physical Relay, ProtectionElement, named inputs, function configuration, differential schemes, protected-object association, explicit action targets and Application validation already exist. |
| Transformer differential | `DifferentialProtectionSchemeConfiguration` | Explicitly supports `protected_object_type="transformer"` and CT measurement-binding membership. Do not create another transformer differential scheme owner. |
| Thermal protection | `core/protection/function_catalog.py` | ANSI 49 Thermal overload is classified PARTIAL, not execution-ready. |
| Protection studies | `docs/architecture/PROTECTION_STUDY_AND_SYSTEM_ARCHITECTURE.md` | The Protection Study is an Application-owned workflow over a network/configuration snapshot. It is distinct from the Protection System and physical equipment commissioning. |

## Gaps established by source inspection

1. `TemperatureInstrument.asset_id` is used by existing source fixtures as the associated equipment identity (for example, transformer and motor IDs), but the current temperature service's `_validate_inventory` validates sensor/interface/receiver terminal references and does not resolve or incarnation-qualify this owning equipment reference. It is therefore not yet a safe canonical equipment association.
2. Temperature alarm/trip bindings carry instrument, signal, consumer and function IDs, but they do not themselves establish that the consumer/function is configured, belongs to the owning equipment, has a valid ProtectionElement, or has a valid action target. Existing Application/Protection validation must remain the authority for those joins.
3. The Protection function catalogue has ANSI 49 as PARTIAL. The inspected catalogue does not provide a declared Buchholz (gas accumulation/oil surge), pressure protection, or oil-level function contract. No unsupported function may be marked implemented or activation-ready by adding only a label or generic channel.
4. Relay supports a THERMAL device classification, but Relay classification is not an executable protection-function implementation.
5. Existing commissioning persistence is specifically a temperature MeasurementChannel approval/revocation record. It is not a general equipment/function commissioning lifecycle and does not prove installed device, physical connection, functional test, trip-circuit operation or operational release.
6. Existing source does not establish a trusted identity/organisational policy provider for approval. Actor ID text alone is not authentication or authorisation.
7. Study-model validation/acceptance must remain a separate provenance and lifecycle from physical commissioning.

## Required implementation sequence

### A. Equipment ownership and identity

- Treat the existing `asset_id` intent as an equipment association only after resolving it against the active canonical Network.
- Add exact equipment-incarnation provenance so replacement equipment cannot silently inherit the former device's monitoring or protection association.
- Keep legacy/unqualified associations visible as unresolved/stale; do not silently bind by reused display tag or ID.
- Project associated monitoring functions from the owning equipment context; do not add sensors or measurement devices as Transformer-owned Core children.

### B. Monitoring and Protection function contracts

- Reuse the existing MeasurementChannel, Relay, ProtectionElement, ProtectionProjectConfiguration, protection dependency/read-model and explicit action-target contracts.
- Add only missing typed function-specific semantics for Buchholz gas/oil-surge, pressure, oil-level and manufacturer-specific monitoring/protection.
- Distinguish indication, alarm, block, trip and permissive outputs; do not infer thresholds, reset behavior, latching, trip target or device applicability.
- Keep physical terminal continuity in InstrumentationWiringService and logical consumer relationships in their existing owners.

### C. Commissioning

- Replace the temperature-only framing with an equipment/function commissioning lifecycle where needed, without implying every equipment record must be commissioned.
- Separate configuration, verification evidence, commissioning approval, out-of-service and revocation.
- Evidence must cover applicable equipment/device identity, configuration revision, physical connection, approved functional test evidence, result, timestamps and responsible identities.
- A configurable organisational identity/policy provider must establish authority. When unavailable, commissioning approval remains blocked. A single authorised engineer may fill prepare/verify/approve roles only where policy permits; otherwise enforce the organisation's separation-of-duties policy.
- Changes to relevant equipment, settings, channels, wiring, function logic or trip mapping invalidate the prior approval by evidence revision/fingerprint; they do not erase history.
- Study model validation/acceptance remains independent.

### D. Operational consumers and studies

- Control receives qualified monitoring signals through canonical MeasurementChannels and existing Control signal mappings.
- Protection receives qualified inputs through RelayInputs/ProtectionElement configuration and produces decisions through existing Protection action mappings and Application breaker commands.
- Equipment status and alarm projections must be read-side joins over canonical source records, not duplicate status authorities.
- Studies consume the appropriate committed network and configuration snapshot, with independent validation and provenance. Physical commissioning is not a substitute for model validation.

## Explicit non-goals

- No independent process-instrumentation subsystem.
- No sensor objects embedded in Transformer or duplicated Core terminals.
- No new MeasurementChannel or inferred engineering values.
- No generic ANSI 63/pressure/oil-level implementation based solely on labels.
- No universal BTD assumption.
- No coupling of study acceptance to physical commissioning.
- No tests, imports, compilation, CI/workflows, startup, runtime, GUI, accessibility or numerical checks under the current source-only instruction.

## Commissioning identity provider decision and implementation

The organisational identity-provider decision is approved. V2 now exposes an injectable provider contract at the Application composition boundary:

- `OrganisationalCommissioningIdentityProvider.authorize_commissioning(request)` is the deployment-owned authentication and policy adapter.
- The provider must authenticate the acting principal and authorize role assignments under current organisational policy. One person may prepare, verify and approve only when that policy permits; otherwise the provider enforces separation of duties.
- Authorization is bound to exact project, activation generation, equipment/function scope, action, evidence revision and fingerprint.
- The Application denies when the provider is absent, unavailable, returns malformed evidence, or authorizes a different project/scope/evidence revision.
- Recovery must explicitly re-inject the provider; otherwise commissioning remains blocked.

This does not yet constitute a complete commissioning workflow. Dedicated append-only commands, evidence capture, audit persistence, invalidation and A3.26 qualification integration remain open. No commissioning approval or operational release is claimed.

## A3.28.1 — Transformer ANSI 87 evaluation safety gate

- The generic differential kernel now refuses every scheme whose protected object type is `transformer`, even when its configured phase-compensation map contains only zero values. This prevents direct kernel callers from treating un-compensated winding currents as a valid transformer differential evaluation.
- The Application evaluation path also returns a typed, fail-closed domain error for transformer schemes before sample evaluation. The error identifies the scheme and protected transformer and states that the winding/CT association and transformer compensation contract is not implemented.
- No settings, phase shift, vector group, winding association, CT ratio or polarity are inferred. Existing non-transformer differential evaluation is unchanged.
- This is a source-level safety boundary, not transformer ANSI 87 implementation or operational acceptance.

## Status

SOURCE AUDIT COMPLETE — IMPLEMENTATION OPEN.
No new monitoring/protection function is represented as implemented or operationally accepted by this audit. Next source tranche: canonical equipment association/incarnation contract and projection, followed by function-specific Protection contracts. Commissioning authorisation and acceptance remain blocked pending a trusted identity/policy provider and approved functional evidence model.


## A3.28.2 — Explicit transformer winding-to-CT association contract

- Added immutable typed records for exactly one HV and one LV winding association. Each record requires a distinct measurement binding, physical CT identity, explicit CT primary side (P1/P2) and explicit current direction. The contract also requires the declared transformer vector-group configuration.
- Added identity validation against the active Core Transformer and an authoritative binding-to-CT identity mapping. The declared vector group must match the transformer's persisted nameplate configuration and its HV/LV winding connections.
- The contract deliberately does not infer CT location from labels, infer polarity/direction, calculate phase compensation, or claim CT commissioning/topology validation. The existing transformer ANSI 87 evaluation safety gate remains active.
- Persistence integration, topology-side validation and the equipment-specific numerical adapter remain open. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks were run.



## A3.28.3 — Live transformer winding-to-CT topology reconciliation

Implemented an explicit, read-only live topology validator on
`TransformerDifferentialWindingContract`. For each HV/LV association it
requires the declared binding to resolve to the declared physical CT, the CT
to remain registered and in service, and the configured transformer winding
terminal to belong to the explicitly declared CT P1 or P2 primary component.
It also compares the live primary-component fingerprint and side with the
persisted binding association. Missing bindings, missing winding terminal
roles, disconnected/mismatched topology, replaced identities, out-of-service
CTs, and stale P1/P2 fingerprints produce diagnostics and fail closed.

The validator does not infer CT polarity, ratio, current direction, winding
connection, phase shift, commissioning validity, or differential compensation.
It is not yet wired into scheme persistence or the differential evaluation
path; the A3.28.1 transformer evaluation block remains authoritative.

Verification: source fetch-back only. No tests, imports, compilation, CI,
workflows, startup, runtime, GUI, or numerical checks were run.


## A3.28.4 — Integral versus external instrument installation identity

The existing Core Measurement source/installation contract now carries an explicit `installation_mode`:

- `integral`: the physical instrument is part of the monitored equipment package. It still retains its own source/interface identity; the transformer is not assumed to contain any particular CT, PT/CVT or health-monitoring device.
- `external`: the physical instrument is separately installed and associated with the monitored equipment through its own installation record. Its electrical terminal/topology validation remains a separate required step for electrical instruments; this classification alone does not prove connectivity or commissioning.
- `legacy_unqualified`: compatibility value for pre-existing installation mappings that do not record the mode. It is deliberately unresolved; location text or naming is not used to infer integral/external status.

New mapping writes persist the mode. Deserialization accepts the previous installation mapping shape and preserves it as `legacy_unqualified`, avoiding silent migration or invented ownership. Instrument source identity remains independent from the monitored equipment identity. Existing winding and monitoring-point association checks remain in force.

This tranche does not implement CT/PT/CVT electrical topology validation, commissioning approval, MeasurementChannel qualification, duplicate active-authority arbitration, transformer differential compensation, or ANSI 87 enablement. A3.28.1 fail-closed evaluation protection remains required. No process-instrumentation subsystem or independent process sensors are introduced.

Verification: source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or numerical checks were run.
