# A3.26 — Temperature MeasurementChannel qualification gate for Control

**Date:** 2026-12-29  
**Status:** FAIL-CLOSED SOURCE GATE INTEGRATED — EXPLICIT COMMISSIONING RECORD OPEN  
**Working branch:** `balance/engineering-workbench-continuation-2026-12-25`

## Implemented gate

- Centralized instrument-backed MeasurementChannel source-family classification for CT/PT/CVT, RTD, thermocouple, temperature interface/transmitter/monitor and thermal-image families.
- MeasurementChannel read projections invoke the Application qualification provider for all channels. Generic non-instrument channels remain `NOT_REQUIRED`; instrument-backed channels require `QUALIFIED`.
- Temperature channels are matched to exactly one active TemperatureInstrument by MeasurementChannel identity and checked against the declared sensor/interface source. Until an explicit temperature commissioning approval record exists, their status is `NOT COMMISSIONED`; ambiguous claims are `INVALID`.
- Per-instrument read models expose channel commissioning status and diagnostics.
- Control Inspector excludes non-qualified instrument-backed channels from source selection and excludes direct Core source selection for instrument-backed equipment.
- Application Control mapping validation rejects non-qualified instrument-backed MeasurementChannels and direct Core instrument sources.
- ControlSignalMapping runtime resolution independently rejects non-qualified instrument-backed channels and direct Core instrument sources. Existing persisted invalid mappings therefore fail closed rather than reaching Control evaluation or dispatch.
- Generic MeasurementChannels marked `NOT_REQUIRED` remain available to the existing Control source path. No new MeasurementChannels, calibration values, ranges, units, thresholds or adapter identities are inferred.

## Explicit limitation

The current TemperatureInstrumentInventory has calibration records but no explicit temperature commissioning approval record. Calibration, physical continuity, acquisition readiness and channel reconciliation are not equivalent to commissioning authorization. Therefore no temperature channel is automatically marked `QUALIFIED`; all temperature instrument-backed channels remain withheld from Control until the approval-record contract and engineer action are defined.

## Ownership

- TemperatureInstrumentService owns the instrument/calibration declarations.
- InstrumentationWiringService owns physical wiring.
- MeasurementChannelService owns channel/sample state.
- Application owns qualification aggregation and project scope.
- Control mapping validation and runtime both enforce the qualification result.
- UI filters choices but does not create or assert qualification.

## Verification boundary

Exact source fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI, accessibility, numerical checks or Control engineer acceptance were performed. Existing legacy mapping migration and project activation behavior remain acceptance items.

## Decision required for the next implementation

Before implementing the positive commissioning command and persistent record, the engineering approval contract must identify the mandatory evidence fields (for example approver identity, approval timestamp, calibration reference, physical route snapshot and channel/acquisition snapshot). Do not infer these fields or automatically promote readiness to commissioned status.
