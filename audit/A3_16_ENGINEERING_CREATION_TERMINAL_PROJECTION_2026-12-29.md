# A3.16 — Engineering creation and terminal projection contract

Date: 2026-12-29
Working branch: `balance/engineering-workbench-continuation-2026-12-25`
Baseline before this record: `2f8e08544c5f6b1a090e135671a112f2e15c58d9`

## Scope

Continue the temperature-sensor lifecycle integration by tracing the trusted creation contract, terminal ownership and the boundary between SLD and Instrumentation presentation.

## Source findings

1. Core owns the physical sensor identities and terminals:
   - `core/model/temperature_sensor.py` defines RTD and Thermocouple.
   - RTD terminal roles are configuration-dependent: 2-wire = A/B; 3-wire = A/B1/B2; 4-wire = A1/A2/B1/B2.
   - Thermocouple terminal roles are POSITIVE/NEGATIVE.
2. The A3.15 Application command/service path exists:
   - `core/application/commands/temperature_sensor_commands.py`
   - `core/application/services/temperature_sensor_model_service.py`
   - `core/application/command_handlers.py`
   These are not yet connected to the canonical CreationDefinition preparation registry.
3. `core/application/creation_schema.py` models a static `terminal_requirements` tuple. It has no parameter-conditioned terminal variants. A single static RTD terminal list would be incorrect for at least two of the three supported wiring configurations.
4. `core/application/creation.py` has a trusted `_CREATE_COMMANDS` allowlist used by `CreationContractRegistry`; the temperature sensor commands are not included in that creation-intent allowlist.
5. `ui/equipment/equipment_registry.py` is expressly the SLD equipment catalogue. It must not be extended with instrument-only RTDs or thermocouples, as doing so would incorrectly make them SLD placement/symbol types.
6. `ui/bootstrap/presentation_bootstrap.py` validates SLD presentation terminal contracts against the SLD equipment registry. It is not an Instrumentation creation catalogue.
7. The physical instrumentation wiring service resolves exact Core equipment identity plus terminal role. That is the correct identity boundary for wiring; a new per-canvas terminal registry would duplicate Core ownership.

## Required contract correction

Introduce a framework-neutral conditional terminal-variant contract in the Application creation schema. It must express a selector parameter and a finite mapping from selector values to exact terminal-role inventories. For RTD, the selector is `wiring_configuration`; the selected variant must resolve to the exact Core role set before command construction. For Thermocouple, the terminal set is fixed.

Propagate this contract through:
- CreationDefinition validation and immutable serialization;
- `creation_contracts_from_definitions`;
- `CreationContractRegistry` validation and trusted command allowlist;
- creation-intent preparation and any UI adapter that consumes these contracts.

The Instrumentation catalogue must consume the neutral contract without registering these sensors in the SLD EquipmentRegistry. The eventual Instrumentation workspace projection must be read-only over the same Core equipment ID and Core Terminal instances.

## Explicit non-decisions

- No new SLD symbol or SLD node is created for instrument-only sensors.
- No duplicate equipment identity or terminal registry is introduced.
- No sensor deletion command is added; dependency closure remains unresolved.
- No terminal designation/numbering policy is invented here. Designation is distinct from Core identity and must be handled by an explicit Application-owned policy.
- No MeasurementChannel is auto-created merely because a sensor is created.

## Evidence status

Source inspection only. No tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI, accessibility or engineering acceptance checks were run. This record does not claim functional acceptance.

## Next implementation slice

Implement the conditional terminal-variant schema and propagate it through the Application creation contract path. Only after that contract is stable should the Instrumentation catalogue consume it and the shared terminal projection/numbering work proceed.
