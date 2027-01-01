# Canonical TCC contract and commissioning provenance reconciliation — 2027-01-01

## Baseline and retained contributions
- Refreshed #2022 at `b035007045f4e63f56934d184a832911bb158562`.
- Rechecked #2225–#2229 and #2230, plus dependent WB-123/#2232 and WB-124/#2233.
- No PR was merged wholesale. #2225's typed scalar/text family schemas, #2227's exact-key catalogue provider, #2229's project-scoped lifecycle/commands, and #2230's deep-immutable read projection were selectively reconciled.
- The #2225 and #2227 request contract edits conflicted. The canonical request now retains typed scalar and text inputs, provider-declared family schemas, exact requested characteristic identity, and an all-or-none manufacturer/model/catalogue-revision tuple.
- Provider results now carry an immutable request identity (device, project, family, configuration revision). Application registry rejects unbound/mismatched results and a characteristic ID different from the exact requested identity.
- Nominal curve operating time must be within the corresponding tolerance envelope at every aligned sample.

## Configuration and commissioning corrections
- Persisted typed textual inputs alongside unit-bearing scalar inputs.
- Each configured input must reference evidence in the same configuration before commissioning; each referenced evidence record must have the exact same source kind, including engineer-entered settings supported by an engineering worksheet. Unrelated evidence elsewhere cannot satisfy the input.
- Commissioning disposition now persists explicit `prepared_by`, `verified_by`, and `approved_by` identities. The trusted organisational authorization provider remains responsible for policy-controlled same-person or separation-of-duties assignments.
- TCC schema-14 device/evidence/input/project deserializers reject missing and unknown fields.
- Project loading no longer silently synthesizes empty TCC configuration data for a schema-14 package missing the mandatory `tcc_configuration` field. The 13→14 migration still creates the explicit empty aggregate for older projects.
- WB-120's deeply detached/frozen `TCCDeviceEquipmentReadModel` from #2230 is retained. It remains read-only and `NOT_CONFIGURED`; it does not infer settings.

## Core equipment/Protection association
- Replaced WB-123's Protection-aggregate-only check with a check against the active Core Network's canonical identity registry and exact Core model types for supported families.
- Breaker/trip-unit, fuse and motor-protection checks require the exact Core equipment object, exact Protection function identity, exact action-target ID/type and a registered Core Relay identity.
- Overcurrent-relay family requires the exact Core Relay identity.
- Transformer-protection and recloser remain fail-closed because the present Core/Protection action contract does not provide an authoritative exact target identity/model contract for those families. No fuzzy or display-name fallback is allowed.
- This is an identity/action-target validation, not a proof of electrical terminal/topology reachability. Topology-aware association evidence remains an explicit acceptance item.

## Calculation boundary
- WB-124 uses the reconciled request/result contract and persisted typed textual inputs.
- Provider source evidence IDs and detailed records must exactly agree and must be linked to the commissioned configuration's evidence.
- Provider identity/version/plugin/family and project/configuration activation fencing remain enforced.
- UI-side WB-115 relay request builders and plugin providers still need to be updated to supply exact requested characteristic IDs and echo request identity. The strict registry intentionally refuses legacy unbound results; no silent result rebinding is performed.

## Verification
- Source files were fetched back from GitHub after each write.
- Focused tests were authored but not executed.
- No imports, compilation, lint/type checks, CI, runtime, GUI, numerical or engineering acceptance checks were run.
- #2022 and all prerequisite PRs remain unmerged; this branch is a dependent draft integration contribution.
