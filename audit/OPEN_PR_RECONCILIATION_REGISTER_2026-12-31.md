# Open Pull Request Reconciliation Register — 2026-12-31

## Purpose and authority

This register records the open contribution inventory observed on 2026-12-31 and defines a safe reconciliation order. It is an integration-control document, not an assertion that any listed implementation has passed review or tests.

Authoritative continuation: PR #2022, targeting root `main` through the canonical continuation branch `balance/engineering-workbench-continuation-2026-12-25`.

Observed #2022 head at inventory refresh: `56b86f0d10844a9a1ead1371026a083c2b4fcbd3`.
The continuation branch pointed to the same SHA at that refresh. This head is moving; re-fetch #2022 immediately before every implementation or integration batch.

Rules:
- Do not commit directly to root `main`.
- Reconcile contributions onto the latest #2022 continuation head, preserving concurrent work.
- Do not merge a PR solely because GitHub reports it mergeable.
- Do not close or supersede a PR until its unique changes are accounted for in a retained contribution.
- Do not copy whole stale versions of shared files such as `bootstrap.py`, `application.py`, `project_persistence.py`, `protection_configuration_service.py`, `main.py`, or workbench panels.
- Keep engineering authority in Core/Application and UI as presentation; preserve exact identity, provenance, transaction, persistence and Study Mode boundaries.

## Inventory

33 open contribution PRs were found in addition to baseline PR #2022. File paths below are the observed PR file lists, grouped by workstream. All PRs were draft at inventory time.

### Workbench lifecycle and SLD annotations
- **#2203** — WB-18, WB-35–WB-37, WB-110–WB-111 consolidated lifecycle contribution. Touches Application/read services, main composition, canvas composition/projection/rendering, Control/Protection/Study/Instrumentation editors, transient result view and registers. This is a broad integration candidate with shared-file collision risk. Review callback ownership, read-model authority, annotation evidence and editor disposal as one cohesive lifecycle slice.
- **#2154** — SLD terminal-anchor geometry audit (register + audit document only).
- **#2152** — draft equipment symbol mirroring (`ui/canvas/graphics_view.py`).
- **#2151** — selected equipment render failures in Inspector (`main.py`, canvas composition, default panels).
- **#2150** — actionable context in render diagnostics (`main.py`).
- **#2149** — authoritative read-model render diagnostic classification (`ui/canvas/sld_canvas_render_system.py`).

Reconcile SLD contributions in dependency order: authoritative diagnostic classification → actionable diagnostic context → Inspector projection → symbol interaction → geometry audit. Check #2203 for overlapping composition/render changes before porting any individual PR. Keep one diagnostic authority and one Inspector projection path.

### TCC protection coordination
- **#2210** — WB-114 integrated TCC Protection Coordination Workbench. Touches Protection panels/workspace and registers/audit requirements.
- **#2211** — editable IEC/IEEE characteristic settings. Touches Application, Protection panel, settings dialog and registers.
- **#2212** — WB-115 provider/coordination core plus bootstrap and project persistence integration.
- **#2213** — reconciled WB-115 core-only contribution: provider contract, coordination projection, breaker timing evidence and tests. Does not yet contain bootstrap or persistence integration.

These four PRs overlap in the Protection TCC panel, characteristic settings, provider/curve composition and shared TCC domain. Treat #2213 as the clean core slice, not as a complete integrated TCC feature. Compare #2212's lifecycle/persistence additions against the current #2022 files and selectively port missing behavior. Integrate #2211 settings only after checking provider contract compatibility and command/persistence semantics. Integrate #2210 UI only after the authoritative Application read model and provider composition are available. Do not merge #2210–#2213 independently without an overlap resolution plan.

### Transformer ANSI 87 / 87T and instrument commissioning
- **#2130** — fail-closed transformer differential evaluation gate.
- **#2131** — transformer 87T compensation contract (audit-only in its current file list).
- **#2132** — winding-to-CT association validation.
- **#2133** — differential association lifecycle persistence.
- **#2134** — association readiness projection contract (audit-only in its current file list).
- **#2135** and **#2136** — overlapping association lifecycle/readiness integrations; same principal implementation file set.
- **#2137**, **#2138**, **#2139** — repeated typed compensation/supervision evidence contract contributions to the same contract path.
- **#2140** — adapter evidence lifecycle/readiness.
- **#2141** — reconciled typed evidence contract contribution.
- **#2142** — evidence persistence and transactional lifecycle.
- **#2143** — reconciliation of evidence persistence/live identity readiness.
- **#2144** — exact scheme-configuration binding/fingerprint.
- **#2145** — CT evidence snapshot primitive.
- **#2146** — fail-closed evaluation gate, overlapping #2130 and later integrations.
- **#2147** — winding/CT association and topology, overlapping #2132–#2136.
- **#2148** — integral/external transformer instrument installation identity, overlaps Protection configuration, measurement source and transformer differential files.
- **#2155** — commissioning approval evidence contract.
- **#2156** — approval persistence and transactional lifecycle.
- **#2157** — integrated approval/live evidence lifecycle.
- **#2158** — broad approval, persistence, live snapshot and Inspector projection integration.

This cluster must be treated as a dependency chain, not 20+ independent merge candidates. Reconcile in this order:
1. Measurement source and transformer installation identity (#2148), fail-closed evaluation gate (#2130/#2146), winding-to-CT association/topology (#2132/#2147).
2. Compensation and supervision contract (#2131, #2137–#2139, #2141); choose one authoritative implementation after comparing blobs and tests.
3. Association lifecycle and readiness (#2133–#2136); compare duplicate branches and retain one canonical implementation.
4. Adapter evidence lifecycle (#2140), persistence (#2142/#2143), exact scheme fingerprint (#2144), CT evidence snapshot (#2145).
5. Commissioning approval (#2155/#2156), live evidence and service integration (#2157), then Inspector projection (#2158).

#2158 is the broadest apparent consolidation candidate, but its large shared-file changes require line-level audit against the latest #2022 and all prerequisite contracts. Do not assume it fully subsumes the earlier PRs until its tree and tests prove that. Preserve reviewer authorization, exact project/device/function/configuration identity, stale revision fencing, transactional undo/redo, persistence round-trip and fail-closed evaluation.

## Baseline and PR branch drift

The contribution PRs target the same continuation branch but were created against several different base SHAs. The latest observed #2022 head is newer than the base recorded by each of the listed PRs. Therefore each PR requires a fresh comparison/rebase or selective port. GitHub's `mergeable` field is not an integration decision; several PRs report false or null, and a true value does not prove semantic compatibility.

The #2022 head advanced during this inventory session. The latest observed value in this register is `56b86f0d10844a9a1ead1371026a083c2b4fcbd3`; re-fetch before using it.

## Integration acceptance gates

A contribution is not considered integrated until:
- its unique behavior is present on the current canonical continuation head;
- duplicate/overlapping authorities have been removed or explicitly justified;
- Application lifecycle registration, project activation/rollback and persistence are complete where applicable;
- read models and UI consume the authoritative service rather than parallel state;
- provenance and exact engineering identities survive save/load and project duplication;
- focused tests are added/updated and actually run, with results recorded;
- facility, modification and remaining-task registers reflect the final integrated state;
- the retained PR is reviewed and merged through the canonical continuation flow.

## Immediate execution queue

1. Refresh #2022 and branch heads; re-evaluate this inventory against current refs.
2. Resolve #2203 first as the consolidated workbench lifecycle/annotation slice; identify which of #2149–#2152 are already contained or superseded.
3. Reconcile the transformer 87T dependency chain from contracts through lifecycle/persistence to #2158's integrated Inspector path.
4. Reconcile TCC core (#2213/#2212), settings (#2211), and UI (#2210) as one cohesive WB-114/WB-115 integration.
5. Only after each consolidated slice passes source-level and test verification should superseded PRs be closed and the retained contribution marked ready for review.

## Current limitations

This inventory is based on PR metadata, commit lists and changed-file lists. It is not a full semantic diff review and does not claim tests, imports, numerical behavior, GUI behavior or CI have been verified. Those checks remain mandatory before marking any slice complete.
