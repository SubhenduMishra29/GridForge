# WB-17 — Real-Time provider and measurement authority audit (2026-12-30)

Contribution: Madhuri PR #2175. Reconciled against the canonical #2022 continuation after the WB-16 workspace preference correction. Renumbered WB-17 because WB-14 is already the Rules provider audit in the canonical Modification_Register.

## Existing live measurement capability

- Application-owned MeasurementChannelService supports active-project, project-scoped sample publication through publish_sample(), with configured source attestation verification, trusted clock/clock-domain checks and project/activation provenance. Sample contracts carry producer/channel identity, sequence, timestamp/time domain, quality, validity/availability and engineering unit.
- Application coordinates authenticated sample publication and measurement-triggered Protection evaluation. This is a bounded execution/input contract, not a general monitoring console or historian.
- ApplicationEventBus is synchronous in-process semantic publication/subscription. MeasurementChannelChanged describes logical channel-definition/authorization changes; it is not every acquired sample and is not durable operational event storage.
- Measurement read services expose channel configuration, bindings, commissioning and read state. They do not establish time-range query, durable retention, aggregation, trending, alarm lifecycle or SOE semantics.

## Existing telemetry UI boundary

- plugins/motor_dynamics/dashboard.py is a motor-study results dashboard driven by StudyCompleted and stored simulation result vectors. It is not a physical live measurement viewer, site-wide monitoring surface or historian trend client.
- Solver-derived measurement bindings and physical sensor samples have distinct provenance and authorization requirements.
- Project/activation-generation fences and subscription cleanup are useful safeguards for future projections but do not supply missing alarm/history services.

## Missing providers and menu disposition

The native Real-Time menu has three disabled entries: Live Monitoring, Live Measurements, and Alarm and Event Console. The inspected V2 source did not establish a composed general-purpose Application provider for these complete workflows.

1. Live Monitoring needs project/site-scoped monitoring read models and UI for source/connection status, sample age, quality, staleness, clock health, provenance and bounded refresh.
2. Live Measurements needs a durable time-series/historian store and query service, retention/aggregation policy, raw-versus-derived lineage, quality-aware range queries, trend projections and exact-sample retrieval.
3. Alarm and Event Console needs distinct typed event/SOE records and alarm instances with rationalized definitions, lifecycle transitions, acknowledgement/shelving authorization, ordering/clock-quality diagnostics, durable history and correlation read models.

Keep all three entries disabled. Do not wire them directly to MeasurementChannelService, ApplicationEventBus or MotorTelemetryDashboard; that would conflate acquisition, semantic configuration events, study result vectors, historian records, SOE and alarm state.

## Architecture and safety boundaries

- Preserve Core as engineering truth, Application as lifecycle/orchestration authority, and Protection/Control as separate decision domains.
- Distinguish event occurrence from alarm state, SOE from historian samples, disturbance evidence from ordinary events, and audit records from operational telemetry.
- Do not label a UI refresh loop or in-process event callback as deterministic/hard real-time. Do not convert a quality flag into an alarm without a domain-owned rationalized rule and lifecycle. Preserve source timestamps, clock domains, sequence, quality, producer identity and project/activation provenance.
- Desktop execution must not be advertised as hard real-time; deadline misses and overruns require explicit detection/reporting.

## Required contracts before enabling menu actions

1. Application-owned acquisition adapter registry with explicit transport capability, producer identity, authenticated trust, clock-domain and project activation binding.
2. Typed sample/read contract with quality, validity, stale/communication-loss states, unit, terminal/instrument provenance, sequence and source/receive/processing times; preserve CT A/A and PT/CVT V/V semantics.
3. Separate bounded monitoring projection and quality-aware time-series historian/query contract, with retention, paging/down-sampling, aggregation lineage and exact-sample retrieval.
4. Distinct typed event, SOE, alarm and disturbance records; preserve source time/quality and sequence, and expose gaps, duplicates, clock steps and synchronization uncertainty without inventing global ordering.
5. Alarm definition/rationalization, priority/consequence/operator response, state machine, acknowledgement/shelving/return-to-normal semantics, role/capability authorization, audit and immutable lifecycle history.
6. Cross-domain correlation/read models that link records without taking over Protection, Control, command, physical feedback or alarm authority.
7. Project/site scope and activation-generation fencing, subscription ownership, bounded queue/backpressure and retryable teardown; UI delivery must not become the acquisition scheduler.
8. Explicit performance/deadline/overrun evidence. Do not claim hard-real-time behavior without a validated execution platform and guarantees.
9. UIActionRouter remains sole menu state/dispatch authority; keep entries disabled until actual Application providers are registered and available.

## Conclusion

No product-code change is justified by this contribution. GridForge has authenticated live MeasurementChannel capability and measurement-triggered Protection integration, plus a motor simulation-results dashboard. It does not yet have a general Real-Time monitoring/historian/alarm/SOE provider suite. Existing disabled menu state is accurate.

## Verification boundary

Static source and architecture-document inspection only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, live acquisition, trust-verifier configuration, historian persistence/query, alarm lifecycle, SOE ordering, retention, authorization or hard-real-time performance checks were run.
