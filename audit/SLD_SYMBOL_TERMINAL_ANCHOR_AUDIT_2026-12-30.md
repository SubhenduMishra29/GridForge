# SLD Symbol Terminal-Anchor Geometry Audit — 2026-12-30

## Authoritative contribution baseline

- Canonical repository: `SubhenduMishra29/GridForge`
- Authoritative continuation: PR #2022
- Exact PR #2022 head used as this branch base: `4b9ed069a6901d0ad6a6ec28963cb0959e568789`
- Canonical continuation branch: `balance/engineering-workbench-continuation-2026-12-25`
- Madhuri contribution branch: `sld/pr-2022-terminal-anchor-audit-2026-12-30`
- This contribution is rebased onto the latest PR #2022 continuation head and targets its continuation branch, not `main`.

## Catalogue and terminal-role coverage

The current #2022 source contains 22 built-in symbol families. Static inspection found matching terminal-role and symbol-anchor keys for all terminal-bearing equipment definitions:

- Line, Cable and Transformer: FROM / TO.
- Switch, Breaker, Disconnector and Fuse: from / to.
- Load, Generator, Synchronous Machine, Motor, Shunt, Capacitor, Reactor, Solar, Battery and Grid: one declared terminal.
- Current Transformer: P1 / P2 / S1 / S2.
- Potential Transformer: primary_a / primary_b / secondary_a / secondary_b.
- CVT: H1 / H2 / X1 / X2.
- Bus: one Core terminal role, with interactive connection points provided separately by the bus-attachment presentation definition.
- Relay: no generic electrical terminal anchors, consistent with its empty terminal-role declaration.

The local anchor coordinates align with the visible lead endpoints in the current renderer-neutral primitives. Battery remains a one-terminal network injection and its glyph does not imply a second independently connectable terminal.

## Transform parity

- Committed `EquipmentItem` applies reflection, uniform scale and rotation to the symbol item. Terminal markers are children at local anchor coordinates; snap points use `mapToScene()`.
- Draft `SymbolPreviewItem` applies reflection, scale and rotation to the preview item. Draft terminal markers are children at local anchor coordinates; draft snap points use `mapToScene()`.
- Application `transform_local_anchor()` implements reflection → scale → rotation → translation.
- Draft mirror flags are top-level presentation fields; committed SymbolBase mirror flags are read from its properties mapping.

The symbol and its local anchors therefore share the same item transform under rotation and mirroring. No coordinate or topology correction was justified by this source review.

## Remaining evidence gap

The terminal-contract reconciler checks role-set parity across EquipmentDefinition, CreationDefinition, SymbolDefinition and optional Core roles. It does not independently prove geometric endpoint coincidence.

All built-in definitions currently set `geometry_reviewed=False` and `terminal_anchors_reviewed=False`. Five IEC 60617 database candidate records remain `in_review`; they are identity/provenance leads only, not proof that GridForge primitive geometry matches licensed IEC artwork. This audit does not approve any symbol or claim IEC/ANSI/IEEE compliance.

A future approval workflow must attach authoritative source revision and independent geometry/anchor review evidence to each symbol variant before changing its review status. It must preserve canonical terminal roles and must not infer or mutate Core connectivity.

## Verification boundary

Source fetch-back and static inspection only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks were run. No Core terminal identity, endpoint reference, connection or electrical topology was changed.
