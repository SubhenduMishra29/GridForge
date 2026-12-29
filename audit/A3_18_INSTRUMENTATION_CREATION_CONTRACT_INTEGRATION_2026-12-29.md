# A3.18 — Instrumentation creation catalogue and terminal resolution
Date: 2026-12-29
Working base: PR #2022 branch `balance/engineering-workbench-continuation-2026-12-25`
Scope: source-only integration of RTD and Thermocouple creation contracts into the Application creation boundary.

## Implemented

- Added `instrumentation_creation_definitions()` in `core/application/creation_schema.py` as a separate instrumentation-domain catalogue.
- RTD definition:
  - selector parameter: `wiring_configuration`;
  - allowed values: `2_WIRE`, `3_WIRE`, `4_WIRE`;
  - exact role inventories: `A/B`, `A/B1/B2`, and `A1/A2/B1/B2`.
- Thermocouple definition:
  - type parameter choices follow the Core enum: `J/K/T/E/N/R/S/B`;
  - fixed roles: `POSITIVE/NEGATIVE`.
- Added the typed RTD and Thermocouple create commands to the trusted `CreationCommandPreparer` command allowlist.
- Application composition now combines the existing SLD creation contracts with the separate instrumentation definitions in the same Application-owned `CreationContractRegistry`. The SLD `creation_definition_for()`, `_BUILTIN_TERMINAL_NAMES`, and UI `EquipmentRegistry` remain unchanged and do not gain RTD/Thermocouple entries.
- Added resolved terminal requirements to immutable `CreationCommitIntent`. Application canonicalization resolves them exclusively from the trusted contract and submitted selector value (or canonical default); unsupported or missing selector values fail closed.
- The selected terminal inventory is therefore available on the canonical prepared intent before command construction. The Core create command continues to create the single Core sensor identity and its own terminal objects.

## Source fetch-back

- `core/application/creation_schema.py`: `6215d0a57c016238d5076b978e9c6158260335ad`
- `core/application/creation.py`: `645e32ade594cc220052d73f0c4955caa5e0d97f`
- `core/application/bootstrap.py`: `a0cf9a35b415f7b501fc9cb3040671314993d316`
- Existing Core command source confirmed: `core/application/commands/temperature_sensor_commands.py`, blob `325c4b98a5d226cbd51f9fb9ee17efa86a3937bf`
- Branch HEAD at record time: `c437613f64c280586d42f8c05d2a833bd431bfda`

## Boundaries and remaining work

- This is an Application creation-contract integration, not a completed Instrumentation workspace UI/catalogue. No UI menu, placement tool, canvas projection, or automatic terminal-numbering policy is claimed.
- Do not create an SLD symbol/node for instrument-only sensors. The SLD equipment catalogue remains power-SLD scoped.
- Instrumentation workspace must project the same Core sensor identity and Core terminal instances read-only; physical wiring remains owned by the Instrumentation wiring service.
- No MeasurementChannel is auto-created. No semantic deletion command is introduced.
- No tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI, accessibility, or numerical checks were run.
- `Modification_Register.txt` and `audit/MASTER_AUDIT_REGISTER.md` remain outstanding after prior HTTP 409 conflicts; this record does not claim those registers were updated.
- PR #2022 remains unmerged; no PR was merged or closed.
