# A3.20 — RTD / Thermocouple MeasurementChannel and acquisition-profile authoring

Date: 2027-01-02
Canonical branch: `balance/engineering-workbench-continuation-2026-12-25`

## Existing Application/Core authority reused
- Existing Core RTD/Thermocouple equipment and terminals remain canonical; this UI does not instantiate sensors, terminals, wiring or SLD nodes.
- Existing `CreateTemperatureMeasurementChannelCommand` already carries both the channel definition and typed acquisition profile in one Application command.
- Existing `MeasurementChannelCommandHandlers.create_temperature_channel` creates the channel, snapshots the acquisition registry into the same transaction, validates/upserts the typed profile, and restores both states on command rollback.
- Existing `MeasurementChannelService` enforces exact source/terminal identity, producer identity, TEMPERATURE/NONE phase, Celsius unit, trusted clock-domain equality, finite scale/polarity/freshness and unavailable initial sample state.
- Existing `AcquisitionProfileRegistry` validates exact Core sensor family/configuration, channel producer/source binding, RTD wiring, Thermocouple type, calibration and coefficient contracts.
- Existing trusted acquisition ingress and adapter runtime remain separate. Authoring an adapter ID does not start hardware or certify a driver.

## Source implementation
- Extended `ui/instrumentation_workspace.py` with an existing-sensor selector and exact Core terminal-role selector.
- Added an Edit-Mode-gated authoring action for RTD and Thermocouple profiles.
- Dialog captures channel/profile/adapter identities, trusted timestamp domain, stale-after duration, channel scale/polarity/nominal value, and the family-specific conversion profile.
- RTD captures exact Core wiring configuration, nominal resistance, Callendar–Van Dusen A/B/C coefficients, lead-resistance correction and temperature limits.
- Thermocouple captures the exact Core type, both polynomial coefficient sets in ascending-power order, and temperature limits. Coefficients are entered explicitly; no standard/vendor values are invented.
- Supports an optional versioned affine temperature calibration record with explicit ID/revision/gain/offset/valid range.
- Uses the atomic `CreateTemperatureMeasurementChannelCommand`; no direct mutation of the registry, Core Network or hardware adapter occurs in the UI.
- Re-fetch of the modified UI source confirms the authoring controls, exact terminal resolution, command dispatch and success feedback are present on #2022.

## Boundaries / remaining work
- This implements the create path. Editing/replacing an existing temperature profile, profile removal/dependency handling and explicit adapter registration/health management remain separate work.
- Existing channel/profile creation requires a current project, Edit Mode, one exact active Core sensor, one exact terminal, canonical producer identity and trusted timestamp domain. Failure remains fail-closed.
- Calibration may be omitted only when no calibration record is declared; no calibration identity or coefficients are inferred.
- No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, numerical or engineering acceptance checks were run. Undo/redo, persistence save/reopen, project-switch and live adapter acceptance remain pending.

## Related contribution reconciliation
- PR #2226 staging: transformer plugin measurement binding/profile/RTD/telemetry files and Study Cases panel are byte-identical to the current #2022 files. Its TCC/dynamics files are older/divergent relative to the newer canonical source and were not copied.
- PR #2256 WB-136: the target already contains the feeder-root, exact Breaker-current/Study-duty, scenario-derived directional evidence and native Zone authoring source markers. Its older branch contains overlapping changes across Application/Protection files; no wholesale copy was applied.
- PR #2257 WB-129: bounded accepted-step delay-history retention is already present in #2022, including the retained interpolation predecessor and Application cutoff at endpoint minus each controller's Teng.
- PRs #2258/#2259: typed feeder-root persistence and short-circuit topology snapshot propagation are already present in #2022. No duplicate source was copied.
- All reviewed contribution PRs remain open/Draft/unmerged unless otherwise stated in the live PR register; no PR merge or closure was performed.
