# WB-143 — SLD reconnect, route preservation and dependency-safe history reconciliation

Date: 2027-01-02
Canonical integration branch: `balance/engineering-workbench-continuation-2026-12-25`
Baseline HEAD inspected: `3630dc186745e56f343051a8ea267d4282992a06`

## Disposition

**WB-143 source implementation is present in the canonical #2022 integration branch.** The previous task-register checkboxes were stale and did not reflect the existing implementation. This tranche reconciles the task register and records the existing source evidence; it does not add a duplicate reconnect authority or replace existing code.

## Contribution scan

- Rechecked open SLD-related contributions, including Madhuri PR #2152 and #2154.
- #2152 symbol mirroring overlaps code already present in the canonical branch; no transplant required.
- #2154 is an audit contribution, not a missing implementation. Its terminal-anchor geometry review is not an implementation to copy.
- No new open SLD implementation contribution was identified for this reconnect/routing/history scope. Contributor branches and PR states remain untouched.

## Source trace

### Interactive selection and reconnect journey

- `ui/tools/select_tool.py` exposes `select_simple_wire_for_reconnect` for unique committed or Draft Simple Wire identities.
- The Inspector-compatible draft entry point delegates to the unified committed/draft selection path.
- `arm_selected_simple_wire_reconnect` and `_arm_draft_wire_reconnect` capture project, activation-generation and document identity; ambiguous, duplicate, stale or locked selections fail closed.
- Keyboard flow supports R to arm, S to choose source, T to choose target and Escape to cancel.
- `on_mouse_move` drives the transient reconnect preview; `_reconnect_snap` resolves exact typed equipment terminals, draft terminals, Bus attachments and supported empty-canvas object snaps. Ambiguous terminals and non-endpoint object hits are rejected rather than falling back to an unsafe nearest endpoint.
- Preview retains the unaffected endpoint and authored route points. A valid endpoint is visibly distinguished before click-to-commit.
- `_commit_draft_wire_reconnect` uses `ReconnectDraftConnectionCommand`; `_commit_committed_wire_reconnect` uses `ReconnectSimpleWireConnectionCommand`. Both re-read authoritative state after the command and distinguish mutation failure from post-commit projection/read-back failure to prevent accidental retry.
- `core/application/draft/handlers.py` validates the captured endpoint pair, project and activation generation, checks the replacement candidate and atomically replaces one endpoint while retaining connection identity, route and layer. It records an exact transactional inverse.
- `core/application/services/simple_wire_service.py` provides the committed Core reconnect path, with expected endpoint identities and project/document/activation fencing.

### Endpoint and route geometry

- Reconnect uses typed endpoint identities and exact snap methods; it does not infer a replacement from a nearby symbol body.
- Source/target choice preserves the opposite endpoint. Existing route points are retained and reoriented in the preview; the command-side draft replacement retains the authored route and layer.
- Committed reconnect synchronizes Core endpoint identities with the SLD companion projection through the canonical Application/SLD path.
- `audit/SLD_CLOSEOUT_REGISTER.md` SLD-43 and its follow-up record source/target reconnect, route preservation, undo/redo and atomic rollback regressions. These tests were not executed in this tranche.

### Dependency-safe deletion, undo/redo and persistence

- SLD-43 records explicit dependency-closed node deletion: attached engineer-owned connections must be removed in the same Application batch; bootstrap preflight rejects omitted dependencies; Core-backed wires remain Core/Application-owned.
- SLD-43 follow-up records source/target reconnect rollback and exact undo/redo route restoration.
- SLD-44 records separate Core Network and SLD presentation persistence, including endpoint identities, transforms, route mode/ownership/bends and collection state, plus dirty-baseline correction and package round-trip regression source.
- These are source-level implementation findings, not runtime save/close/reopen or history acceptance.

## Task-register reconciliation

- SLD-08 and SLD-09: **SOURCE IMPLEMENTED** — interactive source/target reconnect, exact endpoint snap, preview, commit/cancel, stale/ambiguous fail-closed behavior and endpoint permutations are present.
- SLD-10: **SOURCE IMPLEMENTED** — dependency-closed deletion is present.
- SLD-11: **SOURCE IMPLEMENTED** — command inverses/history coverage for reconnect, deletion and route edits is present in source and regression fixtures.
- SLD-12: **SOURCE IMPLEMENTED** — Core/SLD persistence and route/identity serialization are present.
- Operational acceptance remains **PENDING** for live interaction, undo/redo, project save/close/reopen and engineering journeys. Source presence is not represented as GUI or runtime acceptance.

## Verification boundary

Source fetch-back only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, persistence round-trip or numerical checks were run. No PR was merged or closed. No contributor branch was rewritten.
