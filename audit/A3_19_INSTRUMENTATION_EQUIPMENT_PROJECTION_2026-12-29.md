# A3.19 — Instrumentation equipment projection

Date: 2026-12-29  
Working branch: `balance/engineering-workbench-continuation-2026-12-25`

## Implemented source

- Added immutable Application read-side DTOs for instrumentation equipment, equipment items and terminal projections in `core/application/read_models.py`.
- Added `NetworkReadService.instrumentation_equipment()` to project the authoritative Network's existing `rtds` and `thermocouples` collections. It reads each equipment object's existing `terminals`; it does not construct or register equipment or terminal objects.
- Added `Application.read_instrumentation_equipment()`. Reads require an ACTIVE project and match the instrumentation wiring service's project ID and activation generation before returning the immutable snapshot.
- Added the read-only `InstrumentationWorkspace` table projection. It refreshes from Application events and releases its own subscriptions through retryable disposal.
- Added `InstrumentationEditor`, registered it through the canonical `EngineeringEditorHost` facade, and added the canonical Instrumentation `WorkspaceDefinition` / navigation route.
- Added region visibility and splitter preference capture/application to the editor so it follows the existing WorkspaceRealizer contract.

## Identity and ownership decisions

- RTD terminal roles are projected from the existing Core configuration: 2-wire `A/B`, 3-wire `A/B1/B2`, 4-wire `A1/A2/B1/B2`.
- Thermocouple terminal roles are projected from the existing Core terminals: `POSITIVE/NEGATIVE`.
- Core `Terminal` does not expose an independent persisted terminal ID or terminal-number field. The projection therefore supplies the established deterministic presentation key from equipment ID plus canonical terminal role (the same equipment-ID/role convention used by the UI terminal factory and endpoint identity adapter). Equipment incarnation is carried separately as provenance. The complete Core endpoint identity remains equipment type + equipment ID + terminal role, as defined by `EndpointReference`; the Network registry guarantees globally unique equipment IDs. This presentation key is not represented as a persisted Core terminal ID.
- The existing `TerminalPoint.terminal_number` field belongs to a physical terminal-block point in the wiring aggregate; it is not a number assigned to an RTD/Thermocouple Core Terminal. No global or project-wide sequential sensor-terminal numbering policy was invented. Displayed terminal identification remains the Core semantic role until a separate designation/numbering policy is explicitly defined.
- The table's endpoint status describes the Core terminal endpoint attachment only; it does not claim physical wiring completion.
- `InstrumentationWiringService` remains the owner of physical instrumentation wiring records, validation and mutation. The workspace does not create MeasurementChannels, SLD power nodes, duplicate terminals or wiring routes.

## Verification and remaining work

- Changed files and register entries were fetched back from the working branch after source updates.
- Source-only inspection and fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI, accessibility or numerical checks were run.
- Engineer acceptance remains pending: project switching and stale-event behavior, actual rendered workspace layout, sensor selection/navigation, physical wiring schedule linkage, terminal numbering policy, and end-to-end instrument commissioning journeys.
- A3.19 is implemented as an initial read-only workspace projection, not a claim that the full instrumentation engineering workflow is complete.
