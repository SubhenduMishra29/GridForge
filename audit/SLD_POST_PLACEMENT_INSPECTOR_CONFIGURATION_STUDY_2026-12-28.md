# SLD Drawing Study — Post-Placement Inspector, Configuration and Persistence
Date: 2026-12-28
Parent: audit/SLD_DRAWING_ACTIVITY_HOW_WHY_STUDY_2026-12-28.md
Previous stage: audit/SLD_EQUIPMENT_PLACEMENT_CONFIGURATION_BINDING_STUDY_2026-12-28.md
Status: PARTIAL — static source trace complete for DraftNetwork Inspector edit path; durable recovery, SLD-only symbol editing and runtime behavior remain open.
Branch: balance/engineering-workbench-continuation-2026-12-25

## 1. Main finding

The post-placement Inspector does not edit the transient CreationContext. It resolves the selected persistent DraftEquipment by draft_id from Application.read_draft_network(), projects its canonical creation parameter definitions into ProjectionState, and submits a typed Application command that updates that same DraftEquipment record. The UI therefore has a real persistent edit path, but that path is still DraftNetwork-backed, not SLD-document-backed.

This confirms the user-visible workflow is not simply “place then configure in transient state”. It is:
- transient CreationContext during the active palette placement gesture;
- persistent DraftEquipment after placement;
- Inspector projection and command-based edits against the persistent draft ID;
- explicit Core promotion only later.

## 2. Selection-to-Inspector read path

1. SelectionProjectionCoordinator observes canonical SelectionManager selection changes.
2. It captures active project/document scope and fences stale selection after project or document activation changes.
3. For a selected object ID it calls Application.read_draft_network() and resolves exactly one equipment record whose draft_id matches the selected identity. Missing or ambiguous identity does not select the first match; projection fails closed.
4. _project_draft() resolves the canonical CreationDefinition from equipment_type and terminal_contract, then combines that definition's parameter schema with persisted engineering_data values.
5. It creates EngineeringParameterState entries including datatype, unit, choices, editability, derived/read-only status, validation metadata, display name, required-before-create, defaults and range limits.
6. ProjectionState uses object_id=draft_id and identity_kind='draft'. _set_panel_target() qualifies it with active project ID, activation generation and SLD document ID before publishing it to PropertiesPanel.

Why: selection is transient UI state; equipment authoring values are persistent Application read-model state. The Inspector must always be rebuilt from the active authoritative read model and fenced against stale project/document targets.

## 3. Inspector editing path

1. PropertiesPanelWidget renders the selected DraftEquipment parameters as controls from the projected EngineeringParameterState definitions. Unavailable, derived or non-editable values are read-only.
2. The Apply button is labelled 'Apply Draft Changes' for identity_kind='draft'.
3. _apply_changes() collects changed values, performs typed conversion through EngineeringParameterEditor.intent_from_projection(), and rechecks that the same target object and exact active project/document scope still own the Inspector.
4. EngineeringParameterEditor emits immutable EngineeringConfigurationIntent. It does not construct equipment-specific commands.
5. For identity_kind='draft', EngineeringParameterEditor.submit() calls Application.prepare_draft_engineering_update(intent), then Application.execute(command).
6. Application.prepare_draft_engineering_update() verifies draft identity/type, resolves the active SLD document's DraftNetwork, reads the existing DraftEquipment by draft_id, merges requested values into existing engineering_data, and creates UpdateDraftEquipmentCommand. It does not create a replacement draft identity.
7. DraftCommandHandlers.update_equipment() resolves the same document-scoped DraftNetwork, snapshots state for transaction undo, calls DraftNetwork.update_equipment(draft_id, engineering_data=...), and registers a guarded inverse.
8. DraftNetwork.update_equipment() constructs a replacement immutable DraftEquipment preserving all fields not changed, clears cached validation state and marks the authoring aggregate changed/revisioned.
9. Application publishes DraftChanged. SelectionProjectionCoordinator refreshes the selected target from the new read model. Successful UI completion is shown only if the submitted target is still the active Inspector target.

Why: the UI submits engineering intent only. Application verifies active document, identity and equipment type; the DraftNetwork command handler owns mutation and undo; the Inspector is reprojected from the new state rather than treating widget values as authoritative.

## 4. Validation semantics

- During initial creation, CreationDraft validates configuration parameters and exposes configuration findings in the transient creation Inspector.
- After placement, the selected DraftEquipment is projected using the canonical CreationDefinition and persisted engineering_data.
- EngineeringParameterEditor performs typed coercion and enforces parameter editability and paired-field requirements.
- DraftNetwork validation is recalculated from its current authoring snapshot. DraftNetwork.update_equipment clears cached validation state so stale diagnostics are not retained after a parameter change.
- Application.read_draft_validation_diagnostics() reconstructs a detached DraftNetwork snapshot and computes validation and required-connection diagnostics from the current saved authoring state.
- CommitNetworkHandler independently re-resolves trusted canonical creation contracts and validates the full commit boundary, including required connection conditions, endpoint compatibility, Core identity collisions and command preparation.
- Core remains authoritative for the final Core equipment and topology validation.

Important distinction: changing an engineering value can clear the cached validation state; diagnostics must be recomputed from the current snapshot. A previously displayed diagnostic is not a durable truth after an edit. Commit-time checks remain authoritative.

## 5. Persistence and reload implications

- DraftNetwork/DraftNetworkCollection serialize DraftEquipment engineering_data, validation_state, presentation, placement, terminal contract, mapping metadata, layer and draft connections.
- Project persistence already stores the DraftNetwork collection separately from the SLD presentations and Core Network. Project activation/bootstrap restores the collection by document identity (established in the parent architecture trace).
- On selection after activation, the Inspector does not rely on a retained widget object or previous CreationContext; it re-reads DraftNetwork and reconstructs parameter definitions from the canonical creation registry.
- This provides a source-level path for preserving and re-editing incomplete placed equipment after project reopen, subject to persistence migration compatibility and runtime verification.

## 6. Why the current path still conflicts with the target architecture

The Inspector edit lifecycle is functionally coherent within DraftNetwork, but it reinforces DraftNetwork as a separate persistent engineering authoring aggregate:
- read: Application.read_draft_network();
- projection: _project_draft();
- edit: prepare_draft_engineering_update();
- mutation: UpdateDraftEquipmentCommand / draft.update_equipment;
- diagnostics: read_draft_validation_diagnostics();
- persistence: DraftNetworkCollection serialization/restoration;
- commit: CommitNetworkHandler.

Simply redirecting the Apply button to SLDController or storing parameter dictionaries in SLDNode.properties would bypass typed Application contracts, document-scoped command handling, undo, validation and creation mapping. That is not an acceptable migration.

The target should retain the proven read/command/projection semantics while changing the durable owner:
- persistent SLD document (or one typed, versioned document-owned authoring collection) owns unbound engineering intent;
- Application read models project that intent to Inspector;
- Application commands update it by stable SLD element identity;
- validation is recomputed from canonical CreationDefinition and explicit endpoint incidence;
- Core remains separate and receives only validated candidate operations;
- SLD identity remains stable through binding;
- save/reopen restores the same parameter values and unresolved status without requiring Core promotion.

## 7. Additional issues and design requirements

1. The selected draft projection currently uses the DraftNetwork equipment ID as Inspector object_id; the target needs a typed identity domain so an SLD node ID cannot collide with a Core ID or another document's SLD ID.
2. _project_draft() reconstructs parameter metadata from the current CreationDefinition registry. Persisted engineering_data survives, but schema/contract version compatibility across application upgrades must be explicit. Store a creation-contract/schema version or provide deterministic migration.
3. DraftEquipment.validation_state is invalidated on update. The Inspector should display recomputed diagnostics with exact parameter/equipment/terminal identity and revision provenance.
4. The current commit button is a separate explicit DraftNetwork promotion action. The desired user experience must distinguish ordinary project save (save drawing and incomplete intent) from Core promotion (validate and create electrical objects). These are not the same operation.
5. The PropertiesPanel supports multiple specialist editors and read-only terminal projections. During migration, their Application ownership and selection routing must be preserved; do not collapse every editor into generic SLD properties.
6. Async/stale project scope is already guarded in Inspector configuration and DraftNetwork commit paths. Equivalent guards must be retained when the persistent SLD document becomes the authoring owner.
7. Undo/redo should restore parameter values, validation freshness, selection target and dirty state without replacing stable SLD identity.

## 8. Target behavior after DraftNetwork retirement

- Select unbound SLD symbol → Inspector reads its typed authoring intent by SLD element ID.
- Edit parameter → Apply submits immutable typed intent to Application.
- Application validates document/project activation and canonical contract version.
- One command transaction updates the persistent SLD authoring record and revision.
- The current Inspector projection refreshes from the new record; invalid values remain visible only as a local retry buffer if the command is rejected.
- Save persists the changed SLD authoring record, even if parameters/connections remain incomplete.
- Reopen reconstructs the same record and diagnostics from its schema version.
- Explicit electrical promotion builds and validates a detached Core candidate; it does not control whether the drawing can be saved.

## 9. Status and verification boundary

Source inspected:
- `ui/projection/selection_projection_coordinator.py`
- `ui/panels/properties_panel.py`
- `ui/panels/default_panels.py`
- `ui/panels/engineering_parameter_editor.py`
- `core/application/application.py`
- `core/application/draft/handlers.py`
- `core/application/draft/network.py`

Static source facts confirm that post-placement parameter edits update the same persistent DraftEquipment identity via Application command execution and are undo-snapshotted. Draft validation cache is cleared and diagnostics are recomputed from a detached snapshot. Project reload restoration is consistent with the already-traced DraftNetworkCollection persistence/bootstrap path, but no save/reopen runtime test was run.

No production code changed. No tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks were run. This Inspector stage remains PARTIAL pending migration design and runtime acceptance.
