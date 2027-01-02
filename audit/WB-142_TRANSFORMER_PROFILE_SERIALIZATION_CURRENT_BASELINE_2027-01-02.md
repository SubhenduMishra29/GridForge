# WB-142 — Transformer profile serialization reapplication

Date: 2027-01-02
Authoritative PR #2022 head at branch creation: `c1f663161c4356fb649722821ad756e1c1dc2c92`.

This branch reapplies the schema-v1 strict `TransformerProfile.to_mapping()` / `from_mapping()` source contract on the refreshed continuation baseline. It validates exact fields and schema, enum and scalar types, boolean/null values, canonical transformer identity, ordered unique Core winding IDs and converter-interface text.

Authority boundaries remain unchanged:
- Core Transformer owns canonical equipment and winding identities.
- The transformer plugin owns construction/capability profile metadata.
- Core ProjectInstrumentationCollection owns physical source and installation records.
- Application MeasurementChannel services own channel publication and mutation.

This increment does not implement the Application-owned project profile aggregate, revision/activation lifecycle, canonical project-package save/load/migration, command authoring, commissioning, adapter health, qualified MeasurementChannel lifecycle or monitoring UI/reporting. Those remain open WB-142 work.

Verification: source fetch-back only. No tests, imports, compilation, CI, package round-trip, startup, runtime, GUI, numerical or engineering acceptance checks were run.

Status: **WB-142 PARTIAL** — plugin serialization contract only.
