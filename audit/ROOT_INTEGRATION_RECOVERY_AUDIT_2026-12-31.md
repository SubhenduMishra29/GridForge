# Root Integration Recovery Audit — 2026-12-31

## Purpose

Establish the current canonical-root integration state before further WB implementation. This audit distinguishes source present in a branch from source merged into canonical `main`, and distinguishes static source presence from tested or accepted behavior.

## 1. Refreshed authoritative baseline

Repository: `SubhenduMishra29/GridForge`

- Canonical `main`: `6330c1bdd9372c98da2ffa7d25b50fa8ac430527`.
- PR #2022 head at audit fetch: `8f82daa6996082397d79337d2dbee31df6c019d4`.
- PR #2022 base: `main` at `6330c1bdd9372c98da2ffa7d25b50fa8ac430527`.
- PR #2022: open, draft, unmerged; GitHub reports `mergeable=false`, `mergeable_state=dirty`, `rebaseable=false`.
- PR metadata reports 2,559 commits, 439 changed files, +74,032 / -2,910.
- Compare endpoint: 2,551 commits ahead, 0 behind, merge base equals canonical main; endpoint returned 300 file records (not the full 438-file PR metadata count).
- Recursive tree at #2022 head: 1,677 entries, not truncated.
- Recursive tree at root main in prior checkpoint: 1,461 entries.

**Interpretation:** #2022 is the active continuation baseline, but it is not integrated into root main. The dirty/non-mergeable state is a release-blocking integration issue. No merge or root-main write is attempted. The PR description's earlier head checkpoint is stale relative to this refreshed fetch; re-fetch before any integration handoff.

## 2. Open PR inventory — 42 contributions in addition to #2022

All 42 other open PRs were enumerated through GitHub's open-PR listing and their changed-file names were retrieved. They remain open/unmerged at the audit snapshot. File-name inventory is not equivalent to a full semantic review; the dispositions below are triage classifications for the next source-parity pass.

| PR | Contribution cluster | Initial disposition against #2022 |
|---:|---|---|
| 2222 | WB-118 manufacturer TCC catalogue | Catalogue source exists in #2022 tree; catalogue tests absent from TCC-related test inventory. Verify source parity and import contract; do not transplant blindly. |
| 2221 | WB-117 provider registry and manufacturer evidence | Registry and provider contract exist in #2022; provider-registry and source-evidence tests absent from current tree. Compare exact source and recover missing tests selectively. |
| 2220 | WB-116 provider registry | Registry source exists in #2022. Overlaps #2221; likely superseded/duplicate source. Preserve only unique tests/docs after exact parity. |
| 2219 | WB-115 TCC UI provider binding | Same UI panel path as #2217; inspect current panel for registry wiring and retain one authoritative adapter. |
| 2218 | WB-115 TCC tests | Test-only contribution; tests absent from #2022 TCC-related test inventory. High-priority selective test integration after API reconciliation. |
| 2217 | Earlier WB-115 TCC UI binding | Duplicates #2219 changed path; superseded candidate. Compare exact patch and keep the better/current implementation once. |
| 2216 | WB-115 TCC core / breaker timing | Core coordination, breaker timing and provider contract paths exist in #2022. Its tests are not present in current tree. Source parity and test recovery required. |
| 2215 | WB-2203 source reconciliation register | Documentation-only; no product source changes. Consolidate audit findings rather than adding another duplicate register. |
| 2214 | Open PR reconciliation register | Documentation-only; based on an older #2022 head. Supersede with this refreshed audit. |
| 2213 | WB-115 reconciled TCC core | Overlaps #2212 and core source already exists in #2022. Exact source/test comparison required. |
| 2212 | WB-115 multi-device TCC projection | Overlaps #2213/#2216; core paths exist in #2022. Inspect bootstrap/persistence differences and preserve only unique validated changes/tests. |
| 2211 | Editable IEC/IEEE TCC settings | Changes shared Application/UI and workbench registers. Existing settings dialog exists in #2022 but is limited to ANSI 51/51N. Potential unique functional contribution; requires detailed review. |
| 2210 | WB-114 integrated TCC workbench | Changes Protection panel/workspace and registers. Current TCC workspace is partial; inspect for unique UI/workspace implementation and reconcile with provider flow. |
| 2203 | WB-18 / WB-35–37 / WB-110–111 consolidated lifecycle | Several source paths are already present in #2022; prior audit found six files byte-identical and stale candidates in shared composition paths. Do not wholesale merge; verify each unique behavior. |
| 2158 | A3.43–46 87T commissioning and Inspector projection | Large combined transformer-protection contribution; overlaps #2157/#2156 and earlier 87T PRs. Requires dependency-ordered source parity and lifecycle review. |
| 2157 | A3.43–45 87T approval/evidence integration | Overlaps #2158/#2156 and earlier 87T PRs; inspect unique code only. |
| 2156 | A3.44 87T approval persistence | Overlaps #2157/#2158. Preserve unique persistence/transaction semantics only after dependency review. |
| 2155 | A3.43 87T commissioning approval | Single contract file plus register/audit; likely included by later 87T PRs. Compare exact source. |
| 2154 | SLD terminal-anchor geometry audit | Documentation-only audit; no product source change. Incorporate findings into one SLD audit register. |
| 2152 | SLD draft-symbol mirroring | UI canvas graphics view plus register. Path exists in #2022; behavior parity not yet proven. |
| 2151 | SLD Inspector render-failure projection | Shared main/canvas/panel paths. Paths exist in #2022; inspect exact behavior and avoid stale shared-file replacement. |
| 2150 | SLD actionable render diagnostics | Main-window shared path. Path exists in #2022; compare exact diagnostic behavior. |
| 2149 | SLD authoritative render diagnostic classification | Render-system path exists in #2022; compare exact classifications and diagnostic identity. |
| 2148 | Transformer instrument installation mode | Protection/measurement paths plus audit. Compare with later 87T association/evidence contributions and current transformer instrument boundary. |
| 2147 | Transformer ANSI 87 winding/CT topology contract | Overlaps #2146 and 87T chain; compare against #2022's current differential implementation. |
| 2146 | Transformer ANSI 87 fail-closed evaluation gate | Overlaps #2147 and later 87T chain; inspect exact fail-closed scope and avoid duplicate evaluator authority. |
| 2145 | A3.42 87T CT evidence snapshot | Source may be included in #2158; compare and retain only unique implementation. |
| 2144 | A3.41 87T scheme fingerprint | Overlaps #2143/#2142 and #2158. Review fingerprint invalidation and evidence lifecycle as one chain. |
| 2143 | A3.40 87T evidence reconciliation | Overlaps #2142/#2144/#2158; inspect unique corrections only. |
| 2142 | A3.38–39 87T evidence persistence/readiness | Overlaps #2143/#2144/#2158; preserve one coherent lifecycle implementation. |
| 2141 | A3.36 87T compensation/supervision contract | Overlaps #2139/#2138/#2137; likely superseded contract variants. Compare exact types and imports. |
| 2140 | A3.37 87T adapter evidence lifecycle | Depends on #2141 contract and overlaps later persistence/approval PRs. |
| 2139 | A3.36 compensation/supervision evidence contract current4 | Competing contract variant; compare with #2141 and #2138/#2137. |
| 2138 | A3.36 compensation/supervision evidence contract current3 | Competing variant; do not integrate alongside later variants. |
| 2137 | A3.36 compensation/supervision evidence contract | Competing variant; determine authoritative head by downstream compatibility. |
| 2136 | A3.34–35 87T association lifecycle/readiness | Overlaps #2135 and later #2158; review as foundational dependency. |
| 2135 | A3.34 87T association lifecycle/readiness | Competes/overlaps #2136; compare exact head and tests. |
| 2134 | A3.32 association readiness audit | Documentation-only. Consolidate with source findings. |
| 2133 | A3.31 differential association lifecycle | Foundation for #2135/#2136; compare current #2022 source and preserve unique transactional lifecycle. |
| 2132 | A3.30 winding-to-CT association | Foundational contract; compare with current #2022 and later association PRs. |
| 2131 | A3.29 87T compensation contract | Documentation-only at changed-file level; inspect contract requirements before closure. |
| 2130 | A3.28 fail-closed differential evaluation | Differential evaluator/service plus audit; foundational safety change. Compare with #2022 and #2146/#2147; do not skip semantic safety review. |


### 2.1 Exact transformer 87T source-parity tranche

A first source-parity tranche was checked against #2022 head `8f82daa6996082397d79337d2dbee31df6c019d4`:

| PR | File | Exact parity | Disposition |
|---:|---|---|---|
| 2130 | `core/protection/differential.py` | Different | Unique fail-closed ANSI 87T guard candidate. |
| 2130 | `core/application/services/protection_configuration_service.py` | Different | Unique Application-side 87T refusal candidate. |
| 2132 | `core/protection/transformer_differential_association.py` | Different | Unique explicit winding-to-CT association contract candidate. |
| 2132 | `core/application/services/protection_configuration_service.py` | Different | Unique association resolver integration candidate; overlaps later service revisions. |
| 2133 | `core/protection/transformer_differential_association_lifecycle.py` | Identical | Already present; do not reapply. |
| 2133 | `core/application/services/protection_configuration_service.py` | Different | Candidate lifecycle service methods; compare against later 87T PRs before selective integration. |
| 2136 | `core/protection/transformer_differential_association_readiness.py` | Identical | Already present; do not reapply. |

The #2130 patch explicitly refuses generic differential evaluation for transformer schemes until a transformer-specific compensation/supervision adapter exists. This is a safety-relevant fail-closed guard and is not present in the inspected #2022 source blob. It must be reconciled with later #2146/#2147 and the combined #2158 branch as one safety chain, not duplicated or selectively omitted.

#2132 provides a separate association-only contract: exact transformer/CT incarnation, winding terminal role, HV/LV side, CT primary side, phase membership, ratio and topology evidence; it does not implement ratio/phase compensation or relay evaluation. This is a potentially unique foundation, but it must be reviewed together with the #2133–#2158 lifecycle, persistence, readiness and commissioning work.

The tree comparisons also confirm that these branches contain many stale baseline files outside their changed-file sets. Never use the whole branch tree as a transplant source; use only the PR's exact changed-file list and compare each changed file's blob/content.


### 2.2 Combined 87T contribution #2158 parity

The combined #2158 head was compared by Git blob identity against #2022. Of the 19 product-source paths in that PR's changed-file inventory:

- 16 source paths are byte-identical to #2022 (including the association, lifecycle, readiness, evidence, approval, and live-snapshot modules).
- Three paths differ: `core/application/application.py`, `core/application/bootstrap.py`, and `ui/protection/protection_workspace.py`.
- The #2158 diffs add Application read methods for transformer commissioning evidence, bootstrap composition for association lifecycle and commissioning services/handlers, and a read-only 87T Inspector status projection.
- `core/application/commissioning_authorization.py`, `core/application/protection_configuration_handlers.py`, association command/read/service modules, evidence/approval contracts and persistence, and `ui/protection/protection_workbench_status.py` are already byte-identical to #2022.

**Disposition:** #2158 is not a wholesale integration candidate. Its 16 identical source files are already integrated. The three differing files are candidate unique integration deltas and must be reviewed against current Application/bootstrap ownership and project lifecycle wiring. The PR contains no new test files in its changed-file inventory; do not treat it as verified acceptance.

## 3. TCC source and integration findings

At the latest #2022 tree, the following are present:

- `core/application/breaker_timing_commissioning.py`
- `core/application/tcc_coordination.py`
- `core/application/tcc_provider_registry.py`
- `core/protection/coordination/tcc_curve.py`
- `core/protection/tcc_manufacturer_catalog.py`
- `core/protection/tcc_provider_contract.py`
- `core/protection/tcc_read_model.py`
- `ui/protection/tcc_settings_dialog.py`

The latest #2022 tree does **not** show the dedicated tests added by #2218, nor the provider registry/evidence/catalogue test files proposed by #2221/#2222. Tests must be recovered selectively and reconciled against the exact #2022 API before being treated as integrated.

Previously inspected source indicates:
- Application constructs and exposes `TCCProviderRegistry`.
- Bootstrap composes `TCCCoordinationApplicationService`.
- The visible Protection TCC UI adapter reads existing Protection TCC read models and assigns the fixed IEC/IEEE provider identity rather than resolving through the Application registry.
- The inspected plot overlay renders nominal characteristic samples but does not render manufacturer operating tolerance envelopes.
- The existing settings dialog explicitly limits its editable scope to ANSI 51 and 51N.
- The multi-device coordination engine remains a projection over authoritative Protection Study grades and breaker timing evidence; it must not become a second grading authority.

**Required correction:** connect registry-selected provider characteristics to the existing Application/Protection read-model path with exact project/study/device identity; render validated tolerance envelopes; keep Protection Study as grading authority; recover tests; do not fabricate manufacturer curves or settings.


### 3.1 Exact TCC source-parity checks against refreshed #2022

A follow-up comparison was performed at #2022 head `8f82daa6996082397d79337d2dbee31df6c019d4`:

| PR | File | Exact blob parity | Disposition |
|---:|---|---|---|
| 2216 | `core/application/tcc_coordination.py` | Identical blob SHA | Already present; do not reapply. |
| 2216 | `core/application/breaker_timing_commissioning.py` | Identical blob SHA | Already present; do not reapply. |
| 2218 | `tests/core/application/test_tcc_coordination.py` | Absent from #2022 | Unique regression source; inspect/adapt and integrate. |
| 2218 | `tests/core/application/test_breaker_timing_commissioning.py` | Absent from #2022 | Unique regression source; inspect/adapt and integrate. |
| 2219 | `ui/protection/protection_engineering_panels.py` | Different blob; PR file 955 lines vs #2022 1,415 lines | Stale whole-file snapshot; do not replace. Extract only genuinely unique method-level behavior after comparing current UI. |
| 2221 | `core/application/tcc_provider_registry.py` | Different blob | PR snapshot is older than #2022; current baseline has stricter validation. Do not replace. |
| 2221 | `core/protection/tcc_provider_contract.py` | Different blob | Current #2022 contract has additional evidence/URL validation. Do not replace. |
| 2222 | `core/protection/tcc_manufacturer_catalog.py` | Different blob | Catalogue source exists in #2022 but current file is a later/different version. Review semantic differences and tests; do not overwrite. |

The #2218 test files were fetched from their PR head and their test names/imports enumerated. They are candidate tests, not verified passing tests. Test compatibility against #2022 must be checked before integration.

The #2219 patch adds a TCC label and a UI adapter, but its adapter directly constructs `TCCCharacteristicResult` with fixed identity `gridforge.protection.iec-ieee` from Application read models. It does not resolve through `Application.tcc_provider_registry`. This confirms that the PR does not solve the provider-registry wiring gap and must not be accepted as the final provider integration.

## 4. Root integration blockers and governance

1. #2022 is not merged into root main and currently reports dirty/non-mergeable.
2. The connected GitHub integration reports read-only permission on canonical root; root merge/write operations are unavailable here.
3. The 42 other open PRs contain multiple clusters of overlapping shared-file changes, especially TCC, SLD diagnostics, and transformer 87T.
4. A PR file path existing in #2022 is not proof that the PR's behavior is integrated; exact blob/source comparison and semantic review are required.
5. A test file in an open PR is not integrated test coverage. The latest #2022 tree currently lacks several TCC regression files.
6. Existing audit/register files contain historical baselines and status language. Update the active register explicitly rather than silently rewriting history or reporting static presence as acceptance.

## 5. Integration order

### Gate A — root baseline
- Resolve #2022's dirty/non-mergeable relationship with root main through an authorized root maintainer.
- Re-fetch #2022 head and main immediately before any new integration commit.
- Produce an exact conflict/source reconciliation report; do not rebase/reset/force-push or merge main without explicit authorized workflow.

### Gate B — open PR reconciliation
- Finish per-file source parity for all 42 open PRs.
- Consolidate duplicate PR families: #2216/#2218/#2219/#2220/#2221/#2222; #2210/#2211; #2130–#2158; #2149–#2154; #2203.
- Assign each PR one disposition: already integrated, partially integrated, unique source to integrate, tests/docs only, superseded duplicate, stale/conflicting, or blocked.
- Preserve contributor branch history and source; do not wholesale merge stale branches.

### Gate C — one authoritative continuation
- Build one fork-side integration branch from the refreshed #2022 head.
- Apply only unique, dependency-ordered source changes and test files.
- Fetch back every changed file; compare branch with refreshed #2022 and report exact ahead/behind and changed paths.
- Keep the PR draft until source, tests and review gates are satisfied.

### Gate D — TCC correction and tests
- Wire provider selection to Application registry.
- Preserve Protection Study grading authority and project/study/device identity.
- Render validated manufacturer tolerance envelopes.
- Add/reconcile provider registry, evidence, catalogue, coordination, breaker timing and UI adapter tests.
- Do not claim tests pass until actually executed.

### Gate E — registers and acceptance
- Update `WORKBENCH_FACILITY_REGISTER.md`, `Modification_Register.txt`, `audit/WORKBENCH_REMAINING_TASK_REGISTER.md` and the master audit register with separate fields/statuses for source implemented, integrated into continuation, tested, engineering accepted and pending.
- Mark root-main integration separately from continuation integration.
- Resume new WB implementation only after the above gates are complete.

## 6. Verification boundary

This report is based on GitHub PR metadata, changed-file inventories, recursive tree snapshots, compare metadata and static source inspection. No tests, imports, compilation, lint, CI, startup, runtime, numerical or GUI checks were run. No engineering or visual acceptance is claimed.


## 7. Follow-up refresh — current continuation head and 87T guard verification

**Refresh timestamp:** 2026-12-31 (latest GitHub metadata fetched in this continuation).

- PR #2022 latest head is now `7dffe707c995c2cbe1d14f1b121947c72ac47654`; PR metadata reports 2,570 commits and 439 changed files.
- Root `main` is now `eaaf7ebec3283f9c7f8d8633e733e0985684ca0c`. The compare reports #2022 is 2,571 commits ahead and 3 behind, with merge base `6330c1bdd9372c98da2ffa7d25b50fa8ac430527`. This is a newer root-main state than the prior checkpoint. The continuation remains dirty/non-mergeable and must not be merged automatically.
- Draft PR #2224 still has base SHA `8f82daa6996082397d79337d2dbee31df6c019d4` and head `241de163a6147c25402b47c3d489f06ca239fb12`. It is a historical audit snapshot, not a current integration branch. The latest root continuation commit is not reachable from the fork branch creation path, so no unsafe rebase or forced ref update was attempted.

### 7.1 Corrected 87T fail-closed disposition

A fresh source inspection of the current #2022 head corrected the earlier candidate classification:

- `core/protection/differential.py` already rejects transformer schemes in the generic kernel with `NotImplementedError`, explicitly requiring equipment-specific winding/CT association and vector-group/phase compensation.
- `core/application/services/protection_configuration_service.py` already rejects transformer ANSI 87 evaluation with `PROTECTION_DIFFERENTIAL_TRANSFORMER_COMPENSATION_UNSUPPORTED` and a blocked evaluation status.
- Therefore, PR #2130's fail-closed behavior is **semantically already present** in current #2022, though the exact source blobs differ. Do not replay #2130's older guard or replace the current error contract.
- The canonical transformer differential association module is present in #2022. PR #2132's older service-level resolver is not a wholesale candidate: the later #2158 chain supplies a separate association lifecycle/readiness and commissioning evidence path. Preserve the current lifecycle architecture and compare any future delta at method/contract level only.
- #2158's three shared files (`core/application/application.py`, `core/application/bootstrap.py`, `ui/protection/protection_workspace.py`) remain non-identical to the contribution branch snapshots. Current #2022 already exposes the read-only 87T commissioning projection and Inspector status. Do not copy the older shared files over the newer continuation.

### 7.2 Current disposition

- #2130: **semantically integrated / exact blob differs**; no transplant.
- #2132: **older association slice superseded by the later lifecycle/readiness chain**; no wholesale transplant.
- #2158: **consolidated source substantially represented; shared composition/UI snapshots differ**; no wholesale transplant.
- #2022 vs root main: **3 commits behind / 2,571 ahead / dirty**; root integration remains blocked.
- #2224: **stale historical audit PR**; not a current continuation of #2022.
- Verification remains static GitHub metadata and source inspection only. No tests, imports, compilation, CI, startup, runtime, numerical, or GUI checks were run.
