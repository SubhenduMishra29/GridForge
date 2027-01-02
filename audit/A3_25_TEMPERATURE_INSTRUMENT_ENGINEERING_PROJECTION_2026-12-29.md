# A3.25 — Per-instrument temperature engineering projection

**Date:** 2026-12-29  
**Status:** SOURCE INTEGRATED — ACCEPTANCE OPEN  
**Working branch:** `balance/engineering-workbench-continuation-2026-12-25`

## Scope

Expose one immutable Application read model per BTD/OTD/WTD temperature instrument. The projection joins the existing TemperatureInstrumentInventory declarations to exact Core sensor identity, declared sensor terminals and lead mappings, intermediary interface, receiver input, calibration evidence, thermocouple cable specifications, physical route continuity, MeasurementChannel reconciliation, acquisition status and Control/Protection consumer evidence.

## Source implementation

- Added `TemperatureInstrumentReadModel` with detached immutable mappings for sensor terminals, interface input/output terminals, receiver input capability, lead polarity mappings, calibration points/provenance, thermocouple cable construction and alarm/trip bindings.
- Added `TemperatureInstrumentService.instrument_physical_continuity_status()`. It checks current Core sensor incarnation, in-service state and the canonical InstrumentationWiringService route; it reports HEALTHY, UNVERIFIED, DISCONNECTED, OUT_OF_SERVICE, REPLACED, MISSING or STALE without mutating inventory.
- Physical route traversal uses incarnation-qualified terminal identity. Legacy references remain visible as STALE and are not silently rebound to a replacement sensor.
- Added `build_temperature_instrument_read_models()` to join immutable project evidence. JOINED requires healthy physical continuity, matched channel source/terminal, a ready acquisition state and declared receiver/interface identity; it does not assert commissioning or functional acceptance.
- Added project/activation-fenced `Application.read_temperature_instrument_details()`. Missing channel/consumer or acquisition dependencies are returned as projection diagnostics and PARTIAL joins rather than silently fabricated data.
- Added `TemperatureInstrumentInventoryChanged` semantic event for execute/undo/redo and connected it to Instrumentation workspace refresh.
- Instrumentation tooltips now expose instrument tag/service, interface, receiver, calibration revision, range, MeasurementChannel, sample validity, continuity and projection diagnostics.

## Ownership boundaries

- Core owns RTD/Thermocouple equipment and its terminals.
- TemperatureInstrumentService owns BTD/OTD/WTD declarations and calibration associations.
- InstrumentationWiringService remains the sole physical cable-core/panel-wire route authority.
- MeasurementChannelService owns logical channels and live samples.
- Acquisition services own adapter/profile/producer state.
- Control and Protection retain their own consumer binding authorities.
- Application owns only the detached join; UI creates no engineering identities.

## Verification boundary

Exact source fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI, accessibility, numerical checks or engineer acceptance were performed. Persistence round-trip, project switching, undo/redo, stale event delivery, complete instrumentation journeys and rendered UI acceptance remain open.

## Next

**A3.26 — Temperature commissioning gate and Control source qualification.** Define the explicit commissioned/qualified status contract and ensure Control source selection consumes only eligible MeasurementChannels. Do not auto-create channels or infer calibration, ranges, coefficients, thresholds or hardware adapter identities.
