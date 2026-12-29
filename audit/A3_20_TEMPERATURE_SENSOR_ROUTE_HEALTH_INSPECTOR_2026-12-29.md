# A3.20 — RTD/Thermocouple route-health Inspector projection

Date: 2026-12-29  
Status: IMPLEMENTED — SOURCE ONLY; ENGINEERING ACCEPTANCE PENDING  
Continuation: canonical PR #2022 via contributor PR #2125

## Scope delivered
- Added immutable `TemperatureSensorRouteHealthReadModel` with project and activation identity, equipment incarnation, terminal role, route IDs, status and diagnostics.
- Added an Application-owned, read-only route-health catalogue for canonical RTD/Thermocouple terminals.
- Classified current route evidence as HEALTHY, DISCONNECTED, OUT_OF_SERVICE, REPLACED, MISSING, STALE or HISTORICAL.
- Active physical routes are distinguished from retired/replaced carrier history; unqualified or mismatched incarnation references are never silently rebound to the current sensor.
- Exposed the projection through the Application facade and rendered it in the existing Properties Inspector for selected RTD/Thermocouple equipment.
- No route, Core object, terminal reference, MeasurementChannel or inventory record is changed by the projection.

## Ownership and boundaries
- Core remains authoritative for sensor identity, incarnation, terminals and service state.
- InstrumentationWiringService remains authoritative for physical carrier inventory.
- TemperatureInstrumentService composes detached read evidence; Application exposes it as a read-only API.
- The existing Properties Inspector presents the projection; no duplicate editor, registry, SLD symbol or route authority is introduced.
- Historical routes remain visible as evidence and are not treated as active endpoint availability.

## Verification boundary
Only GitHub source fetch-back and static source inspection were performed. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, keyboard/accessibility or numerical checks were run. Persistence round-trip, undo/redo interaction, live project-switch behavior and engineer acceptance remain pending.
