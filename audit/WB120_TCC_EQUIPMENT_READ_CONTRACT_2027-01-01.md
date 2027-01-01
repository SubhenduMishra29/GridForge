# WB-120 — TCC equipment identity/read contract (2027-01-01)

## Baseline and overlap reconciliation
- Refreshed authoritative continuation PR #2022: head `b035007045f4e63f56934d184a832911bb158562`.
- PR #2225 already contains registry-driven relay UI selection, relay SLD/TCC selection synchronization, and provider-returned tolerance-band rendering. Those paths were not copied.
- PR #2227 contains exact-key manufacturer catalogue provider integration. It was not copied.
- PRs #2225, #2226 and #2227 remain open drafts at the time of this audit; no root integration is claimed.

## Implemented
- Added `TCCDeviceEquipmentReadModel`, an immutable Application read-side projection from the existing `ElementReadModel`.
- Exact directly modelled families are currently limited to breaker and fuse. Unsupported/associated device families are rejected instead of being inferred from an adjacent equipment object.
- Preserves canonical equipment ID, project/configuration revision supplied by the Application caller, display label, source attributes, service state and existing configuration-review status.
- Explicitly reports `NOT_CONFIGURED` for TCC provider inputs. Generic equipment attributes and configuration-review completion are not misrepresented as manufacturer-specific protection commissioning.
- Added focused contract tests for identity, family mapping, review-state preservation, unsupported-family refusal and immutability.

## Deliberately not claimed
- No persistent TCC device/provider association has been added.
- No manufacturer/model or commissioned protection setting is inferred from generic equipment attributes.
- Trip-unit, recloser, motor-protection and transformer-protection associations require explicit canonical subassembly/protection configuration authority before they can be projected.
- This read model is a safe identity bridge, not a complete provider request or Protection Study evidence record.

## Verification
- Source and contribution overlap were statically inspected.
- Tests, imports, compilation, lint, CI, runtime and GUI verification were not run.
