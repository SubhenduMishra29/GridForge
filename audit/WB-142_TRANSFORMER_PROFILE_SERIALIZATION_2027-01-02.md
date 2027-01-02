# WB-142 — Transformer profile serialization contract

Date: 2027-01-02
Baseline: `14ba13f449afc12c6c31431f4a60d05a2e472519`

## Existing authority retained
- `core.model.transformer.Transformer` remains the canonical equipment and winding identity owner.
- `plugins.transformer.profile.TransformerProfile` remains the plugin-owned construction/capability profile.
- `plugins.transformer.telemetry` continues to define the typed catalogue and telemetry contracts.
- `core.measurement.ProjectInstrumentationCollection` remains the project-owned physical source and installation authority.
- Application MeasurementChannel services remain the only publication and channel mutation authority.

## Source increment
- Added `TRANSFORMER_PROFILE_SCHEMA_VERSION = 1`.
- Added strict `TransformerProfile.to_mapping()` and `TransformerProfile.from_mapping()`.
- The mapping preserves exact transformer identity, ordered winding IDs, family, insulation, cooling, rated/operating frequency envelope, tap-changer and monitoring capability flags, and optional converter interface.
- Deserialization rejects unknown/missing fields, unsupported schema, invalid enum values, malformed scalar types, duplicate/invalid winding identities and non-canonical text; it does not silently coerce IDs.
- Project identity and revision lineage are explicitly excluded from the plugin profile mapping and must be owned by the Application project aggregate.

## Remaining WB-142 work
- Project-scoped Application profile aggregate and revision lifecycle.
- Project-package save/load integration and migration.
- Operator profile/catalogue authoring and source installation binding.
- RTD commissioning persistence and explicit commissioning lifecycle integration.
- Adapter registration/health lifecycle, qualified MeasurementChannel provisioning/update/removal and consumer invalidation.
- Monitoring UI/reporting and authorized save/reopen, project-switch, driver, rollback and engineer acceptance.

## Verification boundary
Source fetch-back and register edits only. No tests, imports, compilation, CI, package save/reopen, startup, runtime, GUI, numerical or engineering acceptance checks were run.

Status: **WB-142 PARTIAL — strict plugin profile serialization contract source implemented; Application persistence and complete transformer monitoring lifecycle remain open.**
