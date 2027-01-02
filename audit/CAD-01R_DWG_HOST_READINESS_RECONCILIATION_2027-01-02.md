# CAD-01R — DWG host readiness reconciliation

**Date:** 2027-01-02  
**Authoritative base:** PR #2022 continuation head `a5d304412b50c871771570de4dc6cc8e0af896a9`  
**Prior contribution:** PR #2275, retained separately because it diverged from the advanced continuation  
**Working branch:** `cad/dwg-production-host-readiness-20270102-reconcile`

## Reconciliation

The continuation advanced from the previous #2022 checkpoint. The prior DWG contribution is six commits ahead and thirteen behind the new baseline, with a common merge base at `cb36db9175e33fe1010c8760ef9622fedc3db784`. It is not safe to force-update or merge the stale branch. This branch was created directly from the new #2022 head and the focused DWG source correction was reapplied without importing unrelated commits.

## Source implementation

- Preserve the existing `EngineeringPluginHost` and `compose_dwg_export_workflow()` ownership boundary.
- Reject an empty symbol registry and any registry containing unreviewed definitions before plugin activation and ODA backend construction.
- Add `DWGHostReadiness` and `inspect_dwg_host_readiness()`, a non-mutating structural diagnostic that reports stable blockers for missing configuration, absent ODA executable file, empty/unreviewed symbol registry, and missing plan-builder factory.
- Export the diagnostic through the plugin package and document its deliberately limited meaning.
- Add regression source for activation refusal and readiness diagnostic outcomes.

The diagnostic does not execute ODA, authenticate reviewer identity, verify engineering semantics of coordinate mappings, or prove revision-consistent snapshot capture. It is not a replacement for the production plan-builder factory.

## Remaining production dependencies

The real deployment still needs the installed ODA executable, externally governed reviewed symbol catalogue, reviewed SLD and Control coordinate transforms, explicit Control component-to-symbol mappings, and a production plan-builder factory binding the existing detached Application/SLD/Control adapters to one consistent project/document revision.

Blender remains downstream 3D panel/cabinet design and visualization. GridForge retains electrical identity, topology, project revision and engineering authority.

## Verification

Source was written and fetched back from the new branch. Tests were added but not run. No imports, compilation, CI, startup, Qt runtime, ODA conversion, persistence, recovery or independent CAD interoperability acceptance was performed.
