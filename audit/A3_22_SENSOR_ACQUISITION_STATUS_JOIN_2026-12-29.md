# A3.22 — Project-fenced sensor acquisition status join

Date: 2026-12-29  
Working branch: `balance/engineering-workbench-continuation-2026-12-25`

## Implemented

- Added immutable `InstrumentationAcquisitionStatusReadModel` and item DTOs.
- Added `Application.read_instrumentation_acquisition_status()` to join:
  - canonical Core RTD/Thermocouple identity and type;
  - the exact MeasurementChannel configuration and live sample;
  - the typed acquisition profile;
  - the profile's declared adapter ID and current runtime adapter registration;
  - sample availability, quality, validity, timestamp domain, sequence, freshness limit and channel commissioning status.
- The join requires ACTIVE project lifecycle and matching project ID + activation generation across MeasurementChannelService and AcquisitionProfileRegistry. It also obtains the existing Instrumentation equipment snapshot under the same Application execution lock.
- Channel/profile matching is by exact Core sensor ID and equipment type. The profile's channel ID is authoritative; channel producer ID must equal the Core sensor ID. Ambiguous unprofiled channel candidates are reported rather than guessed.
- Added an adapter-ID-only runtime read method; adapter objects are never exposed in the read model.
- Added activation-generation ownership to AcquisitionProfileRegistry. Profile upsert/remove preserves the active generation; project activation/deactivation updates it.
- Runtime adapter registrations now capture project ID + activation generation. `run_profile`, `run_all` and the read-side adapter identity lookup reject/ignore registrations from an earlier project generation. Reopening or switching projects therefore requires the adapter to be registered again for the new generation.
- Extended the Instrumentation workspace with channel/profile/adapter/quality/validity/status columns and an explicit refresh control. It also refreshes on MeasurementChannelChanged and existing project/network/equipment events.

## Status semantics

- `NO_CHANNEL`, `PROFILE_MISSING`, `AMBIGUOUS_CHANNEL`, `PROFILE_CHANNEL_MISSING`, `PROFILE_SOURCE_MISMATCH`, `ADAPTER_NOT_REGISTERED`, `ADAPTER_IDENTITY_MISMATCH`, `NO_VALID_SAMPLE`, sample validity values such as `STALE` / `INVALID`, `CHANNEL_NOT_COMMISSIONED`, or `ACQUISITION_READY`.
- `ACQUISITION_READY` means the exact profile, declared adapter, channel and current sample satisfy the read-side checks. It is not a declaration that the field instrument has passed full commissioning or calibration acceptance.
- Adapter registration does not yet publish a dedicated Application event; the workspace therefore provides a manual refresh control for adapter registration changes. Channel creation and project/network changes refresh through existing events.

## Remaining

- Add producer diagnostic details, sample age and explicit adapter health to the joined status.
- Add an Application event for adapter registration/unregistration and use it for automatic projection refresh.
- Join physical instrumentation wiring/interface and terminal-block schedules with this status without moving wiring ownership.
- Add Control consumer mapping and restrict Control signal pickers to explicitly commissioned/qualified channels.
- Complete project-switch, adapter re-registration, acquisition failure/rollback, and engineer workflow acceptance after tests/runtime/GUI checks are authorized.

## Verification

- Source fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI, accessibility or numerical checks were run.
