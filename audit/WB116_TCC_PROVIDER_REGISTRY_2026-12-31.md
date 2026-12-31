# WB-116 — Application TCC provider discovery and lifecycle

Date: 2026-12-31

## Baseline and reconciliation
- Refreshed authoritative PR #2022 head: `8eb6c9d412beb6aee52649119a082266f274e495`.
- The baseline already contains the immutable TCC characteristic contracts, the multi-device coordination engine, breaker timing evidence lifecycle, and the WB-115 Protection Coordination Study UI adapter.
- No WB-115 source or UI implementation was copied or duplicated.
- The new branch is four commits ahead and zero commits behind the continuation branch at final compare.
- Changed source is limited to the Application provider registry, its public export, Application composition, and focused tests.

## Implemented
- Added `TCCProviderRegistry` as an Application-owned, thread-safe registry. Provider implementations and device physics remain plugin-owned.
- Added immutable `TCCProviderDescriptor` with canonical provider/plugin identity, semantic versions, explicit supported device families and availability.
- Added explicit plugin registration and factory-created provider validation against descriptor identity, version and family declarations.
- Added deterministic discovery by plugin and provider identity.
- Added fail-closed family resolution. If multiple providers support a family, callers must explicitly select one rather than receiving nondeterministic selection.
- Added result provenance validation so a provider cannot return a characteristic attributed to another provider/version.
- Added identity-checked unregister to prevent one plugin teardown from removing another owner's replacement registration.
- Composed the registry into the Application facade and exported its public API.

## Boundaries and remaining work
- No provider physics or manufacturer curves are fabricated. Fuse, breaker, trip-unit, recloser, motor and transformer providers still require plugin-owned implementations backed by manufacturer/standard evidence.
- The registry is an explicit lifecycle API; automatic plugin discovery/loading and provider preference persistence are not claimed.
- The current WB-115 UI adapter still binds ANSI 51/51N Application read models. Connecting the new registry to the existing panel, adding family-specific plugin providers, manufacturer tolerance evidence rendering, and SLD↔TCC selection synchronization remain follow-on work.
- Existing Application TCC coordination still owns composition of provider-produced curves with Protection Study grades and breaker timing evidence. This registry does not introduce a second grading engine.

## Verification
- Source files were fetched back from the fork after writes.
- Final compare: 4 commits ahead, 0 behind the refreshed #2022 continuation head.
- Tests, imports, compilation, lint/type checks, CI, numerical acceptance, runtime and GUI checks were not run. No passing status or engineering acceptance is claimed.
