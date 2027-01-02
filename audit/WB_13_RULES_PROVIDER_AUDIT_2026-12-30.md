# WB-13 — Rules menu provider and authority audit (2026-12-30)

## Existing validation authorities
- Application-owned ValidationService validates authoritative Network/equipment invariants and SLD associations/connection diagnostics, returning typed ValidationIssue/ValidationResult records with severity and project revision context.
- Application.validation_service() and Application.validate_project() expose the project validation entry point; validation is read-only and does not mutate Core or authorize actions.
- Core/domain services own semantic constraints. Control, Protection and Studies retain their own typed configuration, runtime and study-preparation diagnostics.
- Messages & Diagnostics provides project-scoped findings, filtering/search and guarded navigation. It is not a rule catalogue or compliance engine.

## Rules menu disposition
Rule Catalogue, Validation Profiles and Compliance Checks remain disabled. Existing ValidationService and Messages & Diagnostics do not provide governed rule packs, immutable profiles or project-scoped compliance assessment/evidence.

## Research boundary
V3 validation research is architectural guidance only; it does not authorize V2 implementation or assert certification/compliance. Candidate standards maps are not verified BIS catalogues or clause-level assessments. Editions, amendments, corrigenda, jurisdiction and Indian adoption require authoritative verification.

## Required contracts
1. Rule identity/version, owner domain, applicability, severity, inputs, evaluator version, evidence and normative status.
2. Standards source registry with exact edition/amendment/clause/jurisdiction, provenance and licensed-content controls.
3. Immutable project-scoped validation profiles with overrides/waivers, authorization, rationale and expiry.
4. Application orchestration over domain-owned evaluators, exact project/revision/dependency fingerprints and typed findings.
5. Separate static, contextual, study-preparation, commissioning and runtime-readiness scopes.
6. Immutable evidence and stale-result detection tied to input snapshots, domain revisions and evaluator/profile versions.
7. Compliance states must distinguish pass, fail, blocked, not applicable and unverified; no compliant verdict/certificate while mandatory requirements remain unresolved.
8. UIActionRouter remains the sole menu action authority; diagnostics remain in Messages & Diagnostics.

## Verification
Static source/document inspection only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, standards verification, clause assessment, profile persistence, authorization or certification checks were run.
