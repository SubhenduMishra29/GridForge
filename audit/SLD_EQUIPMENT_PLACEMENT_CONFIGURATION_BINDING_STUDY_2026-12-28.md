# SLD Drawing Study — Equipment Placement, Configuration and Binding
Date: 2026-12-28
Parent study: audit/SLD_DRAWING_ACTIVITY_HOW_WHY_STUDY_2026-12-28.md
Status: PARTIAL — placement lifecycle statically traced; Inspector edit/reload, full binding coordinator and runtime behavior remain open.
Branch: balance/engineering-workbench-continuation-2026-12-25

## 1. Scope

Trace one equipment placement from tool activation and transient CreationContext through pointer placement, preview, persistent authoring command, parameter/terminal state, validation, Core command preparation, transactional commit and SLD/Core identity binding. Establish why each state boundary exists and whether it fits the target single persistent SLD workflow.

## 2. Actual lifecycle established from source

### A. Tool activation and transient creation session
- `ui/creation/creation_context.py` defines CreationContext as the active session owner and CreationDraft as mutable transient creation intent.
- CreationDraft contains CreationDefinition, equipment type/tool ID, parameter schema and values, validation state, placement position/orientation, acquired endpoints, preview state and lifecycle phase.
- CreationContext explicitly says neither object is Core or persistence/study state.
- CreationDefinition is declarative: parameter definitions, command type, ID field, parameter/endpoint mappings, topology/terminal requirements, conditional requirements and preview/configuration policies.
- Why: the active palette gesture needs a temporary place to collect parameters, orientation and pointer state without creating a Core object or mutating the project on every mouse event.

### B. Position-first placement
- `ModelPlacementTool.on_mouse_press` first checks whether an initial press is an electrical insertion gesture on an existing Simple Wire. If so, it delegates to ElectricalInsertionTool; no placement state is created by this branch decision.
- Otherwise the first placement press resolves a placement snap, stores the logical position in CreationDraft, marks it previewing and activates the transient preview.
- Subsequent endpoint acquisition is separate and only occurs when the definition declares an initial endpoint requirement.
- Why: the engineer can place a symbol before wiring/configuration is complete. A physical terminal existing on a symbol does not mean every terminal must be connected during the initial placement gesture.

### C. Preview versus persistence
- Pointer movement updates the transient CreationDraft/preview. This is not the persistent project record.
- `place_creation_draft` then resolves a trusted Application creation contract using `application.creation_contract_registry`.
- It requires a valid placement position, captures the active SLD layer, parameter values, acquired endpoint references, presentation state and validation state, plus trusted terminal/parameter/endpoint/command mappings.
- It submits `AddDraftEquipmentCommand` with the active SLD document ID.
- On success it selects the draft identity, ends the CreationContext interaction, clears transient tool state and reports that the equipment was placed as a draft.
- Why: a user gesture must become durable and undoable without constructing authoritative Core equipment prematurely. The trusted Application registry prevents UI-supplied schema metadata from defining what Core will accept.

### D. Persistent authoring record
- `DraftCommandHandlers.add_equipment` resolves the document-scoped DraftNetwork, parses DraftEquipment, records an undo snapshot in the supplied Transaction, and adds the item.
- DraftNetwork is scoped by project ID and activation generation, has its own revision/snapshot identity, and serializes equipment and connections.
- DraftEquipment carries a draft ID, type, display name, terminal contract, engineering data, endpoint declarations, placement, presentation, validation state, layer, and canonical mapping/requirements.
- Why: incomplete equipment can survive tool deactivation and project save/reopen without pretending it already exists in Core.

### E. Configuration and validation
- CreationDraft validates parameter values against CreationDefinition and distinguishes configuration, placement and terminal acquisition findings.
- It explicitly does not validate topology; the comment states the Application DraftNetwork connection graph is the topology authority.
- The current UI CreationDraft validation is transient. The durable DraftEquipment record stores values and a validation-state mapping, but the full reloaded Inspector/configuration workflow must be traced separately.
- At commit, CommitNetworkHandler resolves trusted canonical contracts again; it does not trust UI-carried schema metadata. It checks document/project/activation scope, draft structure, required-connection diagnostics, terminal compatibility, Core identity collisions and command preparation before mutating Core.
- Why: configuration completeness, terminal existence, and actual connectivity are distinct dimensions. A configured device can remain unwired; a visible terminal is not proof of a valid connection.

### F. Core candidate preparation and deterministic identity
- CommitNetworkHandler derives a deterministic Core ID from equipment type plus draft ID (for example, `{equipment_type}-{draft_id}`).
- It detects duplicate/colliding Core identities before mutation.
- It resolves endpoint mappings only from actual DraftConnection graph incidence. DraftEquipment endpoint declarations are not promoted as a second topology authority.
- It prepares all Core equipment commands using CreationCommandPreparer and trusted canonical contracts before executing any child command.
- It orders equipment commands by draft-owned endpoint dependencies, rejecting cycles before mutation.
- It prepares all Simple Wire commands before the first Core mutation.
- Why: deterministic mapping permits stable cross-reference; preflight avoids partial object creation; graph incidence avoids phantom connectivity; dependency ordering ensures referenced equipment exists before dependent equipment is created.

### G. Transactional promotion
- The handler registers restoration of the draft authoring snapshot in the same Transaction, executes prepared equipment and wire commands through the existing command executor, then clears the active DraftNetwork only after successful preparation/execution.
- The prior static remediation record states the Application pre-commit coordinator replaces draft-owned SLD representations with Core-bound projection-owned representations in the same transaction, retaining the stable draft presentation identity.
- Why: equipment creation, connection creation, draft retirement and SLD/Core rebinding must behave as one engineering operation with one undo journal. A failure must not leave a half-promoted drawing.

## 3. Current identity model

| Identity | Owner / purpose | Must not be confused with |
|---|---|---|
| Tool ID / equipment type | CreationDefinition and palette semantics | Project equipment identity |
| CreationDraft session state | UI transient interaction | Persistent authoring state |
| Draft equipment ID | Application authoring identity | Core equipment ID |
| SLD node ID | Persistent drawing/presentation identity | Draft or Core equipment ID |
| Core equipment ID | Authoritative Core identity | Symbol/node identity |
| Terminal role / endpoint reference | Explicit electrical connection incidence | Symbol anchor coordinate |
| Draft connection ID | Persistent authoring wire identity | Core Simple Wire identity (may be retained where contract permits) |

The exact stable SLD-node ID and replacement mapping must be checked against the current `Application._coordinate_pre_commit` implementation and SLDService; this pass relies on the existing static remediation record for that integration claim.

## 4. Why this is not yet the desired single-SLD authoring model

The current workflow has three distinct layers of state:
1. transient CreationContext/CreationDraft for active placement;
2. persistent Application DraftNetwork/DraftEquipment for uncommitted engineering intent;
3. persistent SLDDocument/SLDNode for drawing presentation.

The first layer is appropriate and should remain transient. The second layer is the separate authoring aggregate the user wants eliminated as a separate Draft SLD lifecycle. The third layer is the desired persistent drawing/document owner.

The migration should therefore:
- retain transient CreationContext for active gesture/parameter editing;
- move durable incomplete equipment intent into the persistent SLD document's element record (or a single document-owned authoring collection, not another parallel network);
- keep the canonical creation contract and all validation/promotion authority in Application;
- preserve explicit terminal/connection intent and typed IDs;
- create detached Core candidates and promote only validated electrical operations;
- keep SLD node identity stable across unbound → bound transition;
- persist every meaningful placement/configuration edit and keep pointer previews transient.

Do not simply delete DraftNetwork or put all engineering schema into SLDNode.properties. SLDNode is currently a presentation structure; a typed, versioned authoring-intent contract is needed so drawing presentation cannot become a second Core schema.

## 5. Findings requiring follow-up

1. `SLDController.add_node` uses AddSLDNodeCommand and is independent of `ModelPlacementTool.place_creation_draft`. The source-level split must be reconciled: is an SLD node created at placement time, only at Core commit, or via a projection/binding coordinator?
2. The current placement path persists DraftEquipment but the user-visible configuration/Inspector path must be traced to establish whether edits after placement update that exact persistent draft ID or a transient CreationDraft.
3. DraftEquipment stores `validation_state`; confirm whether durable diagnostics are recomputed from trusted Application contracts after reload rather than trusting stale UI findings.
4. CommitNetworkHandler derives Core identity deterministically from draft ID. The target design must decide whether this mapping remains stable or whether a first-class binding record is preferable, especially for import/copy/merge and duplicate handling.
5. The existing commit flow appears to require an explicit Commit Network operation. The target user requirement is saveable SLD at any state; clarify that save must persist the drawing/authoring intent without requiring electrical promotion.
6. Verify how unbound SLD symbols are projected, selected, inspected and reopened before and after Core binding.
7. Verify transaction inverse behavior for failed commit, undo of commit, redo, and project save/reopen.

## 6. Recommended target placement contract

A placement operation should create one persistent SLD element with:
- immutable SLD element ID;
- equipment type and versioned canonical Application contract reference;
- symbol/presentation data and logical position/orientation/layer;
- typed engineering parameter values (possibly incomplete);
- explicit terminal inventory and connection requirements;
- explicit endpoint/connection intent, if any;
- status: unbound / bound / needs-attention;
- diagnostics/provenance and revision metadata;
- optional Core equipment binding ID only after successful promotion.

CreationContext remains ephemeral. It creates/edits this document-owned authoring record through Application commands. Core receives only validated equipment/connection commands. SLD presentation is never converted wholesale into Core objects.

## 7. Status and verification boundary

- Source inspected: `ui/tools/model_placement_tool.py`, `ui/creation/creation_context.py`, `core/application/creation_schema.py`, `core/application/draft/network.py`, `core/application/draft/handlers.py`, `core/application/commands/draft_commands.py`, `core/application/bootstrap.py`, `ui/sld/sld_controller.py`.
- Prior static integration evidence reviewed: `audit/DRAFT_NETWORK_COMMIT_REMEDIATION_2026-09-28.md`.
- Placement/commit logic statically traced; no end-to-end acceptance claim.
- No production code changed.
- No tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks were run.
