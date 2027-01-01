# WB-123 — TCC provider request/result provenance reconciliation — 2027-01-01

## Source reconciliation

- Working base: PR #2022, `balance/engineering-workbench-continuation-2026-12-25`.
- Madhuri source reviewed: PR #2225 (WB-115) and PR #2227 (WB-119), including their latest provider contract, Application registry, manufacturer catalogue and plugin adapter.
- Preserved the typed scalar input definitions and per-family input schema from WB-115.
- Preserved WB-115 textual provider attributes without coercing them into numeric values.
- Preserved WB-119 exact manufacturer/model/family/characteristic/catalogue-revision identity as an all-or-none request key.
- Reconciled both contributions into the canonical provider contract rather than selecting either conflicting file wholesale.

## Implemented source changes

- `core/protection/tcc_provider_contract.py`: typed scalar/text inputs; family input definitions and exact schema validation; exact catalogue request identity; echoed request provenance fields on results; nominal operating time must remain inside its corresponding tolerance band.
- `core/application/tcc_provider_registry.py`: descriptor-owned per-family input schemas; exact scalar schema validation; provider identity/version validation; strict request/result echo equality for project, equipment, family, configuration revision and catalogue identity; exact requested characteristic enforcement.
- `core/protection/tcc_manufacturer_catalog.py`: exact-key catalogue profiles now create results bound to the originating request and reject profile/request identity mismatch.
- `plugins/tcc/manufacturer_catalogue_provider.py`: manufacturer catalogue adapter forwards the exact request into result construction.
- `core/protection/__init__.py`: public exports for reconciled typed provider contracts.

## Safety and integration boundaries

- No curve equations, interpolation, inferred manufacturer values, or invented catalogue profiles were added.
- Registry rejects missing or mismatched request provenance. Legacy providers that do not echo provenance are intentionally not accepted for authoritative TCC calculation until adapted.
- Non-relay provider families require declared typed input schemas. The legacy overcurrent-relay compatibility path remains available pending migration of its descriptor declarations.
- Provider results remain provider data; this does not commission device settings or prove the canonical Core equipment/Protection-function association.
- WB-121 commissioning evidence/source-kind association and Prepared/Verified/Approved disposition remain separate open gates.
- UI calculation/curve presentation, full SLD cross-highlighting and commissioning acceptance remain pending.

## Validation boundary

- Source-only review and fetch-back only.
- No tests, imports, compilation, CI/workflows, startup/runtime, GUI or numerical checks.
- Acceptance remains pending; this change is not a merge authorization.
