# WB-142 — Transformer profile serialization contract (refreshed baseline)

Date: 2027-01-02
Authoritative continuation baseline: `SubhenduMishra29/GridForge` PR #2022 head `e6463118f5427371729438a31ed679ee1226d78a`.
Supersedes the earlier serializer-only draft based on `14ba13f449afc12c6c31431f4a60d05a2e472519`.

## Source increment preserved
- Reapplies the strict schema-v1 `TransformerProfile.to_mapping()` / `from_mapping()` contract on the refreshed continuation head.
- Requires exact fields and schema; validates enum values, numeric/boolean/null types, canonical transformer identity, ordered unique winding IDs and converter-interface text.
- Keeps Core `Transformer` as equipment/winding identity authority and plugin `TransformerProfile` as construction/capability metadata.
- Project identity, profile revision lineage, Application transaction authority and project-package persistence are not represented by the plugin profile mapping.

## Reconciliation
- The prior draft PR #2271 was based on the older continuation head and is non-mergeable against the latest #2022 head. This branch is a clean source reapplication from the latest head, not a merge of the stale draft.
- Existing Core project instrumentation and Application MeasurementChannel authority remain unchanged.
- No Application-owned profile aggregate, revision lifecycle, project-package save/load/migration, commissioning lifecycle, adapter-health integration or monitoring UI is claimed by this increment.

## Remaining WB-142 work
1. Define the Application-owned project profile aggregate and immutable revision/activation lifecycle.
2. Integrate that aggregate with the existing canonical project package save/load and migration path.
3. Add command/service authoring and exact Core Transformer/winding validation.
4. Integrate source installations, commissioning evidence, adapter health, qualified MeasurementChannel lifecycle and consumer invalidation.
5. Complete monitoring UI/reporting and authorized save/reopen and project-switch acceptance.

## Verification boundary
Source fetch-back only. No tests, imports, compilation, CI, project-package round-trip, startup, runtime, GUI, numerical or engineering acceptance checks were run.

Status: **WB-142 PARTIAL** — strict plugin profile serialization source is preserved on the refreshed baseline; Application persistence and the transformer monitoring lifecycle remain open.
