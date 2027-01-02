# WB-118 manufacturer TCC catalogue integration — 2026-12-31

## Contribution and baseline

- Source: PR #2222, WB-118 manufacturer TCC family catalogue contract.
- Target: PR #2022 branch balance/engineering-workbench-continuation-2026-12-25.
- PR #2222 was based on an earlier #2022 head and changes only a new Core module, its public export, tests and an audit note. The source module was selectively ported; no shared Application files were copied.

## Integrated source

- core/protection/tcc_manufacturer_catalog.py: immutable TCCManufacturerCurveProfile and frozen TCCManufacturerCatalogue.
- Profile identity is exact across manufacturer, equipment model, TCCDeviceFamily, catalogue revision and characteristic ID.
- Each profile requires at least two strictly increasing current samples, one-to-one aligned operating tolerance bands, and at least one TCCSourceEvidence record whose manufacturer/model match the profile.
- Catalogue lookup is exact-key and fail-closed; no fuzzy model/family/revision fallback is provided.
- to_characteristic_result preserves curve samples, tolerance bands, evidence IDs and detailed source evidence.
- core/protection/__init__.py exports the catalogue and profile types.

## Corrections made during integration

- Changed the catalogue container to a frozen, slotted dataclass so the profile tuple cannot be reassigned after construction.
- Used collections.abc.Iterable for the constructor contract.

## Boundaries and outstanding work

- No manufacturer curves, settings, ratings, fuse data, breaker timings or tolerance values were fabricated. No real manufacturer profile is included.
- Source evidence is traceability metadata only; it does not authenticate the publication, confirm the transcription, prove commissioning, or grant protection acceptance.
- Real catalogue ingestion, manufacturer publication verification, plugin-owned providers for all seven families, UI provider selection, tolerance-band rendering and source-reference display remain open.
- Synthetic tests from #2222 were not copied under tests-later. No tests/imports/compilation/CI/runtime/numerical/GUI checks were performed.

## Status

PARTIAL / OPEN. WB-118 Core catalogue contract is integrated and exported. Real data, plugin providers, UI integration and engineering acceptance remain outstanding.
