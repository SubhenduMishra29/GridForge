# WB-124 — commissioned-only TCC calculation engine

Date: 2027-01-01

## Baseline and dependency
- Started from dependent WB-123 branch head `b0b2189eb7935e8954a3bd37eee70d02d3b773e4` (PR #2232), which itself stacks on WB-121/122 PR #2229.
- #2022 remains open at `b035007045f4e63f56934d184a832911bb158562`. #2225–#2229 and #2232 were refreshed; none is merged. WB-124 therefore remains a dependent draft contribution.
- Reused the existing Application provider registry, immutable provider request/result contracts, canonical TCC configuration aggregate, Protection Study result and breaker-timing evidence service. No second provider registry or curve authority was added.

## Implemented
- Added `TCCCalculationApplicationService`, which only calculates exact commissioned configurations belonging to the active project and activation generation.
- Revalidates exact equipment/Protection-function association, provider ID/version/plugin/family/availability, manufacturer/model/characteristic/catalogue revision, source evidence and configuration revision.
- Builds provider requests exclusively from explicitly commissioned unit-bearing inputs. No inferred settings, manufacturer curves, CT scaling, interpolation, or breaker clearing-time assumptions are introduced.
- Fences publication by re-reading the active configuration aggregate and project generation after plugin execution; stale project/configuration/provider results are rejected.
- Composes validated curves with the existing Protection Study coordination engine and existing accepted breaker timing evidence.
- Extended `TCCCharacteristicRequest` with all-or-none exact manufacturer/model/characteristic/catalogue identity fields so the #2227 catalogue provider contract can be consumed without losing provenance.

## Boundaries / integration still required
- The calculation service is implemented as an Application service module. Its composition-root exposure and UI/read-projection invocation must be integrated with the actual Application-owned registry lifecycle in a follow-on integration pass; this batch does not claim end-to-end UI wiring.
- Provider source authenticity remains the responsibility of the plugin/catalogue governance process. This service validates declared identity and traceability, not the truth of external publications.
- The current WB-123 association validator remains the canonical association gate; it is not a substitute for the complete physical topology proof.
- Multi-device coordination grades still come from the authoritative Protection Study result; this service does not recompute protection grading.

## Verification
- No tests, imports, compilation, lint/type checks, CI, runtime, GUI, numerical or engineering acceptance checks were run.
- No claim of runtime correctness or merged root integration is made.


## 2027-01-01 integration correction
- The commissioned-only calculation service is now registered in the Application composition root and receives the canonical TCC configuration service, Application-owned provider registry, exact active-project scope provider, Core/Protection association validator and breaker timing evidence service.
- The Protection TCC panel has not yet been switched to invoke this service; UI/read-projection wiring remains open. Draft configurations remain non-executable.
- Generic characteristics may omit manufacturer/model/catalogue revision as a complete tuple; when catalogue identity is present, provider evidence manufacturer/model must match it. Exact characteristic identity and linked source-evidence IDs remain mandatory.
- Source-only fetch-back; tests/imports/compilation/CI/runtime/GUI/numerical acceptance not run.

- The editor now captures the exact provider source-evidence ID, allowing the commissioned calculation's evidence-ID subset check to succeed only when the engineer links the exact provider evidence record. It does not synthesize a provider evidence identity.
