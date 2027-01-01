# WB-126 — provider-schema-driven TCC device configuration — 2027-01-01

## Baseline and concurrent reconciliation

- Started from WB-125 PR #2236 head `9f23eaf52cf8652020b47d428060a18aec7fa08e`.
- Refreshed #2022 and the open TCC cluster before implementation. #2235, authored by Subhendu, independently covers provider request/result provenance; it is complementary to the UI/editor work here and is not represented as merged or superseded.
- Preserved the #2234 contract/commissioning stack and the #2225 provider selection, tolerance-envelope and SLD-selection contribution. No whole-PR merge was performed.

## Implemented

- Added `ui/protection/tcc_device_configuration_dialog.py`, a reusable, provider-schema-driven editor for exact `TCCDeviceFamily` values.
- The editor lists only currently available providers that declare an exact input contract for the selected family. It creates dynamic numeric controls from the provider's declared names, units, minimums and maximums, and dynamic text controls from the declared text-input names.
- Provider identity (provider ID/version/plugin ID), project scope, exact equipment identity, Protection-function identity, device family, manufacturer/source owner, model, characteristic ID and catalogue/source revision are persisted in a draft `TCCDeviceConfiguration`.
- The dialog validates scalar and text inputs against the selected provider family contract before creating the immutable configuration.
- Scalar source provenance can be entered as engineer-entered, manufacturer publication, standard publication or commissioning test. Publication/test values require explicit evidence metadata, and the evidence record is linked directly to every scalar input. Engineer-entered values may remain draft-only without evidence.
- Draft creation uses `CreateTCCDeviceConfigurationCommand` through `Application.execute()`; no UI-side service mutation or persistence shortcut was introduced.
- Save is fenced to the captured active project/activation generation and Edit Mode. Study Mode cannot mutate base engineering data.
- Added a Protection TCC panel entry point for the exact selected ANSI 51/51N relay and Protection function. It opens the shared schema-driven editor for the relay family and refreshes after a successful save.
- Text-only schemas are blocked because the current persisted `TCCDeviceConfiguration` contract requires at least one scalar input. No artificial scalar is inserted.

## Important scope limits

- The dialog is family-generic, but a family becomes configurable only when an available plugin provider registers that family and a complete input schema. The current Protection TCC panel entry point is for the existing relay (ANSI 51/51N) selection. This change does not invent or register breaker, fuse, trip-unit, recloser, motor or transformer provider implementations.
- The existing TCC equipment read projection directly models breaker and fuse identity but deliberately leaves `tcc_input_status=NOT_CONFIGURED`; it is not evidence that settings exist or are commissioned.
- The editor creates draft configurations only. Trusted Prepared/Verified/Approved commissioning, revocation, provider execution and commissioned-only Study calculation remain in their existing Application lifecycle/services and are not bypassed.
- Existing configuration editing/successor revision UI, evidence amendment UI, and family-specific equipment-inspector entry points remain follow-up tasks.
- Manufacturer curves, ratings, tolerances and characteristic data are not generated or assumed.

## Verification

- New and modified source files and register updates were fetched back from GitHub.
- No tests, imports, compilation, lint/type checks, CI, runtime, GUI, persistence round-trip or numerical engineering checks were run. Acceptance remains pending.


## 2027-01-01 integration correction
- The draft editor now requires an exact characteristic ID but permits generic non-catalogue characteristics without manufacturer/model/catalogue revision. Those three catalogue identity fields must be either all supplied or all omitted.
- The configuration contract mirrors the existing provider request contract's all-or-none catalogue identity rule. Commissioned calculation still requires exact provider/characteristic identity and traceable source evidence; manufacturer/model evidence matching applies when a catalogue identity exists.
- The Application composition root now exposes the commissioned-only TCC calculation service. Protection TCC panel invocation/read projection remains pending; this dialog only creates drafts.
- Source-only fetch-back; no tests/imports/compilation/CI/runtime/GUI/numerical checks run.

- Evidence capture now requires the exact source-evidence ID and document locator details when evidence is supplied. The editor no longer fabricates an evidence UUID that cannot match the provider's source-evidence identity. Per-input mixed-source evidence editing remains a follow-up; the current editor applies one evidence record/source kind to the scalar input set.
