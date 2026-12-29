# A3.17 — Conditional terminal-variant contract implementation
Date: 2026-12-29
Working base: PR #2022 branch `balance/engineering-workbench-continuation-2026-12-25`
Scope: source-only Application creation-contract implementation.

## Implemented

- Added immutable `ConditionalTerminalVariantRequirement` to `core/application/creation_schema.py`.
- Added `CreationDefinition.terminal_variants` with validation that:
  - each selector references a declared enum parameter;
  - variant keys cover the selector's enum choices exactly;
  - selector declarations are unique;
  - variant terminal roles are non-empty and unique; and
  - static and conditional terminal roles do not overlap.
- Added `CreationDefinition.resolve_terminal_requirements(values)` to resolve the exact static-plus-selected terminal inventory.
- Serialized terminal variants in `creation_contracts_from_definitions()`.
- Extended `CreationContractRegistry.configure()` in `core/application/creation.py` to validate and freeze the serialized variant records against the canonical parameter contract.
- Added `CreationContractRegistry.resolve_terminal_requirements(equipment_type, values)` to resolve the trusted terminal inventory and reject missing/unsupported selector values and duplicate resolved roles.
- Existing static contracts remain supported; the built-in SLD terminal catalogue was not extended with RTDs or Thermocouples.

## Source fetch-back

- `core/application/creation_schema.py` blob: `c6ba45624ad1f37226c10bad433a21fef7af7fa1`
- `core/application/creation.py` blob: `1f81af5e0f5911ad86a7f3f31045c616f8b4d52d`
- Branch HEAD: `3214ceea5dd0c12f444526262a7546955f98cf0c`

## Not yet integrated / acceptance remains open

- No RTD or Thermocouple instrumentation-specific CreationDefinition catalogue has been added. Their definitions must remain outside the SLD `_BUILTIN_TERMINAL_NAMES` catalogue and SLD `EquipmentRegistry`.
- The current Draft/CreationCommitIntent serialization and UI adapter propagation still use the existing static terminal metadata shape. The next slice must carry the selected variant through creation-intent preparation and the instrumentation-specific catalogue without allowing draft-supplied metadata to override the trusted Application contract.
- RTD wiring configuration must resolve exactly to the Core model roles: 2-wire `A/B`, 3-wire `A/B1/B2`, 4-wire `A1/A2/B1/B2`. Thermocouple remains `POSITIVE/NEGATIVE`.
- No sensor creation contract has been registered in the SLD creation pipeline; no SLD sensor symbol/node or duplicate terminal registry is introduced.
- No tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI, accessibility, or numerical checks were run.
- `Modification_Register.txt` and `audit/MASTER_AUDIT_REGISTER.md` remain outstanding because the previous register updates encountered HTTP 409 conflicts; this audit note does not claim those registers were updated.
