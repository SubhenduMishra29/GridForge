# WB-142 — Transformer monitoring profile, bindings and project lifecycle

Date: 2027-01-02  
Canonical branch: `balance/engineering-workbench-continuation-2026-12-25`

## Source implementation

This tranche extends the earlier Application-owned atomic telemetry ingress.

- `plugins/transformer/profile.py`: strict schema-v1 mapping serializer/deserializer; canonical equipment/winding identity and scalar/boolean/null validation. Exported through `plugins.transformer`.
- `core/application/transformer_profiles.py`: immutable project-scoped profile aggregate with per-transformer monotonic revision high-water marks; optimistic put/remove; activation-generation fences; transactional undo compensation; persisted exact telemetry-point → Core MeasurementChannel bindings; binding add/remove commands; and validation through the existing plugin binding resolver.
- Binding validation resolves the active Core Transformer and exact ordered winding IDs, exact Core MeasurementChannel identity, signal/unit/phase compatibility, terminal-backed CT/PT/CVT inputs, and for winding temperature the exact physical source interface plus project installation association to the transformer/winding.
- `core/application/application.py`: transformer telemetry ingress now requires the active authored profile, uses the persisted binding set (caller-supplied bindings must match it exactly), and rejects telemetry catalogue points outside the profile-enabled catalogue before delegating to the existing atomic MeasurementChannel frame publisher.
- `core/application/events.py`: added project/activation-scoped `TransformerProfileChanged` events for profile and binding mutations.
- `core/application/bootstrap.py`: composes profile commands/service, activates/rebinds the aggregate with project state, restores the previous aggregate on failed activation, and passes it through the canonical save path.
- `core/persistence/project_package.py` / `migration.py` / `project_persistence.py`: advanced project schema 14→15; strict 14→15 migration; canonical save/load/validation; and clone/fork project-ID rebinding through the existing canonical identity rebind.
- `ui/instrumentation_workspace.py`: adds engineer-authored transformer family/insulation/cooling/rated-frequency profile creation and exact telemetry-point-to-MeasurementChannel binding add/remove actions. It does not create Core transformer equipment or invent winding identities.

## Existing lifecycle authorities reused

- Physical source and installation identity remain in Core `ProjectInstrumentationCollection`; transformer binding validation checks its source/interface/installation and monitored transformer/winding identity.
- Generic Application `AcquisitionRuntimeService`, `AcquisitionHealthService`, adapter registration/unregistration and `AcquisitionAdapterChanged` event publication already exist and are reused. No parallel adapter registry or driver lifecycle was introduced.
- Telemetry remains authenticated and published only through Application `MeasurementChannelService.publish_samples`; no direct plugin-to-Core sample mutation.

## Remaining WB-142 work

- A dedicated transformer physical-source/installation authoring workflow and commissioning UI is not yet complete; the binding path validates an existing exact installation but does not create one.
- Adapter health/diagnostic projection specific to transformer monitoring, alarm/trend presentation and transformer monitoring reports remain open.
- Digital Boolean telemetry remains unsupported by the canonical numeric MeasurementChannel contract; no Boolean-to-number coercion was introduced.
- Full save/close/reopen, clone/fork, rollback, undo/redo, adapter lifecycle and engineer-journey acceptance remain pending.

## Verification boundary

Source fetch-back and static inspection only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, numerical, hardware, persistence round-trip or engineering acceptance checks were run.


## Follow-up hardening — activation and save validation

- Candidate project activation now revalidates every persisted transformer binding after the candidate physical instrumentation and MeasurementChannel services have been activated. A missing/ambiguous channel, stale Core identity, incompatible terminal/source, or missing/mismatched winding installation rejects activation inside the existing project-state compensation boundary.
- Project save repeats the same binding validation against the exact active Network, MeasurementChannel service and ProjectInstrumentationCollection before writing the canonical package.
- The profile collection enforces project-wide uniqueness for both telemetry point IDs and Core MeasurementChannel IDs. Profile replacement cannot silently retain bindings against a changed profile; bindings must be removed/revalidated first.
