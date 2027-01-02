# WB-142 — Transformer monitoring Application ingress and atomic telemetry frames

Date: 2027-01-02
Canonical branch: `balance/engineering-workbench-continuation-2026-12-25`

## Existing transformer plugin contracts reused
- `plugins/transformer/profile.py` defines transformer family/construction profile and exact ordered Core winding-ID reconciliation.
- `plugins/transformer/telemetry.py` defines typed telemetry catalogue points, immutable samples/snapshots, validation, explicit plugin-point → Core MeasurementChannel bindings, and attestation checks.
- `plugins/transformer/measurement_binding.py` requires exact transformer equipment ID, unique plugin point and Core channel IDs, compatible signal/unit/phase, and real CT/PT/CVT terminal source or installed physical source interface for winding temperature.
- RTD conversion/commissioning contracts remain in `plugins/transformer/rtd.py`; producer authentication, clock, sequence, channel and project scope remain owned by MeasurementChannelService.

## Source correction
- Added `Application.publish_transformer_sensor_snapshot(...)` as the host-owned publication boundary. It acquires the shared Application execution lock, requires an ACTIVE project, and verifies exact project ID, active Network object, project instrumentation ID, MeasurementChannel service project ID and activation generation before handing the batch to the plugin contract.
- The Application supplies only its canonical active MeasurementChannel registry, ProjectInstrumentation collection and `MeasurementChannelService.publish_samples` atomic frame ingress.
- Changed `publish_active_transformer_sensor_snapshot(...)` to delegate to the Application boundary. The plugin no longer inspects/retains host Network, instrumentation or channel-registry internals.
- Changed `publish_transformer_sensor_snapshot(...)` to validate every telemetry sample, resolve every exact binding and verify every attestation before publication, then submit one `MeasurementSamplePublication` sequence through `MeasurementChannelService.publish_samples`.
- All samples in a transformer snapshot must now carry one exact authenticated project/activation/timestamp/clock-domain/acquisition-frame identity. Missing/mixed frame identities fail before any channel sample mutates.
- Reuses the existing atomic frame transaction: all channels commit together or are restored together; notifications occur only after the full frame is committed. No per-channel partial publication loop remains in the active path.

## Boundaries and remaining work
- This increment closes Application ownership and atomic publication only. Transformer profile persistence/revisioning, catalogue authoring, source/installation binding UI, sensor installation lifecycle, adapter registration/health, channel provisioning/update/removal and dependency invalidation are not claimed complete.
- Electrical transformer quantities still require explicit real CT/PT/CVT MeasurementChannel bindings; winding temperature requires the declared physical source interface and installed project source record. Estimated points cannot masquerade as physical sensor inputs.
- Core MeasurementChannel currently rejects Boolean raw values; digital transformer telemetry encoded as bool cannot be published as a Core measurement sample and remains an explicit source-model gap (do not coerce bool to numeric).
- No tests/imports/compilation/lint/type checks/CI/workflows/startup/runtime/GUI/numerical/engineering acceptance checks were run. Save/reopen, project-switch and rollback acceptance remain pending.
- Status: **WB-142 PARTIAL — Application-owned, atomic sensor telemetry ingress SOURCE IMPLEMENTED; complete transformer monitoring lifecycle NOT IMPLEMENTED.**

- The Application boundary also resolves `snapshot.equipment_id` against the active Network read model and requires exactly one Core Transformer with that identity before any telemetry validation/publication proceeds.
