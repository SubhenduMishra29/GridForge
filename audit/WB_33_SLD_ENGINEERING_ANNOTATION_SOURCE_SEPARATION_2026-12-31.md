# WB-33 — SLD engineering annotation source separation (2026-12-31)

## Reconciled baseline
- Canonical continuation PR: `SubhenduMishra29/GridForge#2022`
- Baseline head used for this contribution: `47077ec0d5a9e87ad667c8925bf755302ca86ea4`
- The earlier draft PR #2188 was closed without merge after the continuation head advanced. This contribution replays the intended SLD Power Flow projection change on a fresh branch from the newer head.

## Source-contract findings

### Calculated study results
- `StudyResultReadModel` carries study identity, project/activation scope, source revision, status and current/staleness state. The SLD study overlay requires a completed, current Power Flow result whose numerical result is successful.
- `EngineeringPowerFlowBusResult` supplies solved voltage in kV and pu plus voltage angle in degrees.
- `EngineeringPowerFlowBranchResult` and `EngineeringPowerFlowTransformerResult` supply terminal MW, Mvar, kA, rating MVA and loading percentage where the relevant rating exists.
- WB-33 projects these values only from the structured result and matches line/transformer result identities to SLD equipment identities. It does not infer values from geometry or labels.

### Live measurements and frequency
- An authoritative `MeasurementChannelReadService` and detached `MeasurementChannelReadModel` already exist. The read model exposes value, unit, signal type, phase, quality, availability, timestamp/domain, sample sequence, stale-after, producer, validity and commissioning qualification.
- Frequency is a supported measurement signal type. However, `SLDCanvasProjection` currently accepts an equipment read-model provider and a selected study result; it does not accept or project a measurement-channel read provider. The measurement configuration model and live sample model are separate, and a safe SLD overlay still needs an explicit source-to-node/terminal mapping and freshness/quality/commissioning gates.
- Therefore WB-33 does not label a nominal/configured frequency as live frequency, nor does it inject a live value without a source mapping. This is a known integration gap, not an absence of measurement-domain authority.

### Equipment ratings and nameplate/configuration data
- `ElementReadModel` exposes canonical equipment attributes and typed engineering parameters; this is the appropriate source for authored equipment configuration/nameplate values.
- The Power Flow result exposes branch/transformer `rating_mva` and `loading_percent`. WB-33 displays the supplied rating alongside the corresponding calculated flow/loading annotation, without deriving a rating.
- Nameplate/configuration values remain distinct from calculated study values. Full type-specific nameplate annotation profiles (for example bus nominal voltage, transformer rated MVA, breaker rated current/interrupting rating, cable rated voltage/current) and their renderer hierarchy are not newly implemented in this batch.

## Implementation
- Retained the existing successful/current StudyResultReadModel gate.
- Bus overlay displays solved voltage in kV and pu when the engineering bus result provides kV, plus angle in degrees.
- In-service branch and transformer overlays display available terminal P (MW), Q (Mvar), current (kA), supplied rating (MVA), and supplied loading percentage.
- Non-finite, missing, out-of-service and unmatched rows are omitted. No value is synthesized.

## Remaining work
1. Add an Application-owned measurement projection input to the SLD presentation boundary, with explicit channel-to-equipment/terminal mapping.
2. Gate live overlays on available/valid quality, timestamp freshness, producer/source identity and commissioning status; retain unit and channel identity in the annotation.
3. Add a distinct nominal/nameplate annotation profile sourced from ElementReadModel attributes and engineering parameters, never merged into study or live overlays.
4. Define whether any frequency display is nominal system configuration or live measured frequency; keep those labels and provenance separate.
5. Complete interactive visual placement/overlap acceptance.

## Verification
Remote source inspection and source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, screenshot comparison, numerical validation or engineering acceptance checks were run. Acceptance remains pending.
