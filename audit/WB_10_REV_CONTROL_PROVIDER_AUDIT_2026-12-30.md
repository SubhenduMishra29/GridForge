# WB-10 — Rev Control provider and authority audit (2026-12-30)

## Existing authorities
- Application RevisionService owns the active project's immutable ProjectRevision, dirty-state comparison, persisted checkpoint bookkeeping and in-memory revision transitions.
- ProjectRevision is a revision-counter snapshot across model, topology, presentation, persistence, instrumentation and protection freshness domains.
- CommandHistory is a state-only undo/redo history container, not a durable release ledger or named revision-tag store.

## Rev Control gap
The native menu has an active Compare / Merge Revisions action and disabled history/tagging and release/approval entries. Existing counters, checkpoints and command history do not establish immutable named revision records, a durable tag catalogue, authenticated approval identity/signature, release state machine or audit-grade approval history.

Do not reinterpret undo history or revision counters as engineering releases. Do not add tag/approval data to ProjectRevision or create a UI-owned history authority. Preserve the existing compare/merge safeguards.

## Required contract
1. Immutable project-scoped revision-tag record with stable ID, source revision snapshot, label, author provenance, timestamp, description and schema version.
2. Application owner and persistence lifecycle with activation isolation, migration, save/load and rollback semantics.
3. Separate authenticated release/approval workflow with actor, authority, decision, evidence, timestamp and immutable transition history.
4. Compare exact source snapshots across model/topology and presentation/equipment/protection freshness domains.
5. Register actions only after providers/read models exist; route through UIActionRouter.

## Verification
Static source inspection only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, persistence, authorization or cryptographic verification were run.
