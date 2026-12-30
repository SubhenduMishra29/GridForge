# SLD Symbol Terminal-Anchor Geometry Audit — 2026-12-30

## Scope and baseline

Repository: `SubhenduMishra29/GridForge` canonical `main`  
Baseline commit: `d3ea68cd9a121c9085a782e9c008517efd036396`  
Implementation stream: `madhuri196mishra-cpu/GridForge`  
Branch: `audit/sld-terminal-anchor-geometry-2026-12-30`

This is a source-level audit of the built-in renderer-neutral SLD symbol catalogue, equipment terminal-role declarations, committed/draft symbol transforms, and the Application terminal-anchor transform. It is not a standards-conformance or GUI acceptance claim.

## Catalogue and terminal-role coverage

The canonical catalogue and EquipmentRegistry each define 22 equipment families:

- Bus: one declared bus role; its interactive endpoints are separate bus attachments, not Core equipment terminals.
- Line, Cable, Transformer: FROM / TO.
- Switch, Breaker, Disconnector, Fuse: from / to.
- Load, Generator, Synchronous Machine, Motor, Shunt, Capacitor, Reactor, Solar, Battery, Grid: one terminal role.
- Current Transformer: P1 / P2 / S1 / S2.
- Potential Transformer: primary_a / primary_b / secondary_a / secondary_b.
- CVT: H1 / H2 / X1 / X2.
- Relay: no electrical terminal anchors in the generic relay glyph.

Static source inspection found matching declared terminal-role and symbol-anchor keys for all terminal-bearing built-in definitions. The defined local anchor coordinates coincide with the corresponding visible lead endpoints in the current renderer-neutral primitives. Bus attachment points are generated from the bus presentation definition and intentionally do not reuse the single Bus terminal anchor. Relay's empty anchor map is consistent with its empty terminal-role declaration.

## Transform parity

- Committed `EquipmentItem` applies local reflection, uniform scale, and rotation to the symbol item. Its terminal markers are children at local anchor coordinates; snap points use `mapToScene()`.
- Draft `SymbolPreviewItem` applies the same reflection, scale, and rotation to the preview item. Draft terminal markers are children at local anchor coordinates; draft snap points use `mapToScene()`.
- Application `transform_local_anchor()` implements reflection → scale → rotation → translation, matching the documented committed-item convention.
- The draft mirror flags are top-level presentation fields; committed SymbolBase mirror flags are read from its properties mapping. The two consumers intentionally read their respective persisted shapes.

Therefore no symbol-coordinate correction was justified by the source evidence in this pass. The transform paths preserve anchor attachment under rotation and mirroring by applying the transform to the symbol and its local anchors together.

## Remaining evidence gap

The current terminal-contract reconciler validates role-set parity across EquipmentDefinition, CreationDefinition, SymbolDefinition, and optional Core roles. It does not independently prove that an anchor geometrically coincides with a rendered primitive endpoint. The SymbolDefinition model has explicit geometry/terminal-anchor review flags and evidence references, but built-in definitions currently set both review flags to false. Five IEC candidate records are explicitly marked `in_review`; their candidate IDs are not evidence that GridForge's current primitive geometry is IEC-compliant. No built-in symbol should be promoted to standards-approved on the basis of this audit.

A future geometry-review workflow must bind each symbol variant to an authoritative source revision and record independent geometry and terminal-anchor review evidence before approval. It must preserve the existing terminal-role contract and must not infer or mutate Core connectivity.

## Verification boundary

Source fetch-back and static inspection only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI, or numerical checks were run. No electrical topology, Core terminal identity, endpoint reference, or connection was changed.
