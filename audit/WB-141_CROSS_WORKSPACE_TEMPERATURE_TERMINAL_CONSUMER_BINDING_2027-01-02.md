# WB-141 — Cross-workspace RTD / Thermocouple terminal and consumer binding

Date: 2027-01-02
Canonical branch: `balance/engineering-workbench-continuation-2026-12-25`

## Existing authoritative chain retained
- Core RTD/Thermocouple equipment and terminal roles remain the only physical equipment identity.
- MeasurementChannel configuration owns the exact source terminal EndpointReference; its detached Application configuration read model exposes equipment type, equipment ID and terminal role.
- `SignalDefinition.measurement_channel_id` is the sole persisted instrumentation-signal-to-MeasurementChannel association. No tag, description, list-position or producer-name inference is used.
- Application receiver reconciliation validates Control mapping against the exact MeasurementChannel ID and declared signal type/phase/unit contract, and Protection input bindings against the exact channel and function input contract.
- Instrumentation endpoint resolution validates exact Control destination (control/component/input), exact Protection binding owner/input/channel, MeasurementChannel configuration and live sample, signal semantics and the directed physical carrier route.
- Control execution resolves only the canonical MeasurementChannel read service. Instrument-backed channels require explicit QUALIFIED commissioning status, acceptable quality/validity, availability, trusted timestamp domain, sequence/freshness and exact destination type/phase/unit contracts. Direct Core reads of instrument-backed equipment are rejected.

## Source correction in this increment
- Updated `ui/control/control_inspector.py` so each instrument-backed MeasurementChannel source candidate is displayed with its exact Core source equipment type, equipment ID and terminal role, rather than only the channel ID and signal semantics.
- The Control Inspector obtains these fields from `Application.read_measurement_channel_configurations()`; it does not infer the terminal from producer identity, adapter ID, source label or the live sample.
- Instrument-backed candidates are withheld when the exact source terminal configuration is missing or incomplete, in addition to the existing explicit QUALIFIED commissioning gate.
- On Add/Update mapping, the Inspector re-reads the active configuration and compares the exact equipment type / equipment ID / terminal role triple with the selected source candidate. A changed, missing or ambiguous source terminal fails closed and requires refresh/reselection.
- Acquisition producer identity remains distinct from Core sensor equipment identity; the UI does not conflate adapter producer ID with sensor equipment ID.
- Existing canonical SetControlSignalMapping Application command, mapping validator, undo transaction, Control execution resolver, instrumentation receiver reconciliation and Protection binding authority are reused unchanged.

## Disposition
- WB-141 cross-workspace RTD/Thermocouple source-terminal provenance in Control consumer authoring: **SOURCE IMPLEMENTED**.
- Existing Control and Protection consumer reconciliation / exact endpoint paths: source present and reused.
- **ACCEPTANCE PENDING:** end-to-end sensor → channel → instrumentation signal → physical wiring → Control/Protection consumer journeys; project activation/switch/reopen; commissioning changes and consumer invalidation; undo/redo; GUI, keyboard/screen-reader and engineering acceptance.
- No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, numerical or engineering acceptance checks were run.

## Remaining WB-141 follow-through
- Complete project-scoped consumer dependency invalidation and refresh on channel/profile commissioning status changes, channel removal/replacement and source-terminal change.
- Confirm every temperature signal endpoint and all supported terminal roles have complete route resolution and owner navigation; composite or multi-channel Protection inputs remain governed by their explicit aggregate contracts.


## 2027-01-02 — consumer-source invalidation and refresh follow-through

- `ControlInspector` now subscribes to the owning Application events that can change source eligibility or provenance: Core element create/update/remove, Network change/commit, MeasurementChannel change, acquisition profile/adapter change, temperature commissioning inventory change, instrumentation wiring change and project lifecycle transitions.
- Event callbacks emit a Qt signal; source catalogue refresh is performed by the Inspector slot, so event delivery from a non-UI execution thread does not directly mutate widgets.
- Refresh re-reads the current Application Control read model and current MeasurementChannel read projections. It preserves the selected source only when the exact source identity remains available; a removed, stale or no-longer-qualified source is not silently rebound.
- If the selected Control component was deleted or its incarnation changed, the Inspector clears its stale project-bound selection rather than applying the old selection to a replacement component.
- `ControlWorkspace.dispose()` now releases the Inspector's exact event subscriptions. Failed unsubscriptions remain retryable and do not clear unrelated subscribers.
- This closes the source-level event-driven invalidation/refresh gap for Control's source picker. It does not claim that every physical route or Protection composite-input journey is complete.

**Updated source evidence**
- `ui/control/control_inspector.py`: `f6c59e16fbeb589ab92df2b43155af90ce50ebc6` (latest fetched blob)
- `ui/control/control_workspace.py`: `d029ea629b4c45517b223b4cd086c52b0f86c83d`

**Disposition:** Control source-catalogue invalidation/refresh is SOURCE IMPLEMENTED; WB-141 remains PARTIAL until remaining endpoint/route coverage and project lifecycle/undo/redo/GUI/keyboard/screen-reader/engineering acceptance are completed. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or numerical checks were run.
