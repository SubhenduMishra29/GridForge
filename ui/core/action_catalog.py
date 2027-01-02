# ============================================================
# GridForge V2 — Canonical Presentation Action Catalog
# Author: Subhendu Mishra
# ============================================================
"""Single source of presentation action metadata."""

from __future__ import annotations

from collections.abc import Iterable
from types import MappingProxyType
from typing import Mapping

from ui.core.action_definition import ActionDefinition
from ui.tools.tool_definition import ToolDefinition


_COMMON: tuple[ActionDefinition, ...] = (
    ActionDefinition("select", "Select", "Select and inspect engineering objects.", "select", None, "selection", True, True, True, "editor", "select"),
    ActionDefinition("move", "Move", "Move the current selection.", "move", None, "selection", True, False, False, "editor", "move"),
    ActionDefinition("pan", "Pan", "Pan the active engineering view.", "pan", None, "navigation"),
    ActionDefinition("zoom_in", "Zoom In", "Zoom into the active view.", "zoom_in", "Ctrl+=", "navigation"),
    ActionDefinition("zoom_out", "Zoom Out", "Zoom out of the active view.", "zoom_out", "Ctrl+-", "navigation"),
    ActionDefinition("fit_view", "Fit", "Fit the active engineering view.", "fit_view", "F", "navigation"),
    ActionDefinition("copy", "Copy", "Copy the current semantic selection.", "copy", "Ctrl+C", "edit", scope="sld", metadata={"editor_type": "sld"}),
    ActionDefinition("paste", "Paste", "Paste the current semantic clipboard.", "paste", "Ctrl+V", "edit", scope="sld", metadata={"editor_type": "sld"}),
    ActionDefinition("delete", "Delete", "Delete the current selection.", "delete", "Delete", "edit", scope="sld", metadata={"editor_type": "sld"}),
    ActionDefinition("undo", "Undo", "Undo the last document-scoped Application command.", "undo", "Ctrl+Z", "history", scope="sld", metadata={"editor_type": "sld"}),
    ActionDefinition("redo", "Redo", "Redo the last document-scoped Application command.", "redo", "Ctrl+Y", "history", scope="sld", metadata={"editor_type": "sld"}),
    ActionDefinition("undo_project", "Undo Project Change", "Undo the latest project-scoped Core/Application mutation.", icon_id="undo_project", category="history", scope="global"),
    ActionDefinition("redo_project", "Redo Project Change", "Redo the latest project-scoped Core/Application mutation.", icon_id="redo_project", category="history", scope="global"),
    ActionDefinition("sld_select", "SLD Select", "Select SLD objects.", "select", None, "sld", True, True, True, "sld", "select"),
    ActionDefinition("sld_move", "SLD Move", "Move selected SLD objects.", "move", None, "sld", True, False, False, "sld", "move"),
    ActionDefinition("sld_wire", "SLD Wire", "Create a terminal-to-terminal SLD connection.", "wire", None, "sld", True, True, False, "sld", "wire"),
)


_SURFACE_ACTIONS: tuple[ActionDefinition, ...] = (
    ActionDefinition("project.new", "New Project", "Create a new project.", shortcut="Ctrl+N", icon_id="new", category="file"),
    ActionDefinition("project.open", "Open Project…", "Open an existing project.", shortcut="Ctrl+O", icon_id="open", category="file"),
    ActionDefinition("project.save", "Save Project", "Save the active project.", shortcut="Ctrl+S", icon_id="save", category="file"),
    ActionDefinition("project.save_as", "Save Project As…", "Save the active project to a new path.", shortcut="Ctrl+Shift+S", icon_id="save_as", category="file"),
    ActionDefinition("project.merge_preview", "Compare / Merge Revisions…", "Compare persisted revision heads in a detached three-way merge preview.", icon_id="merge", category="file"),
    ActionDefinition("project.close", "Close Project", "Close the active project.", shortcut="Ctrl+W", icon_id="close", category="file"),
    ActionDefinition("project.clone", "Clone Project…", "Create a detached copy preserving Control component incarnation identity.", icon_id="clone", category="file"),
    ActionDefinition("project.fork", "Fork Project…", "Create an independent project with remapped Control component incarnation identities.", icon_id="fork", category="file"),
    ActionDefinition("application.exit", "Exit", "Exit GridForge.", shortcut="Alt+F4", icon_id="exit", category="file"),
    ActionDefinition("edit.select_all", "Select All", "Select all visible objects.", shortcut="Ctrl+A", icon_id="select_all", category="edit", scope="sld", metadata={"editor_type": "sld"}),
    ActionDefinition("edit.cut", "Cut", "Copy and remove the selection.", shortcut="Ctrl+X", icon_id="cut", category="edit", scope="sld", metadata={"editor_type": "sld"}),
    ActionDefinition("edit.box_select", "Box Select", "Select objects inside a rectangle.", category="edit"),
    ActionDefinition("edit.move", "Move", "Move selected objects.", category="edit"),
    ActionDefinition("edit.drag_move", "Drag Move", "Drag selected objects through the Select tool.", category="edit"),
    ActionDefinition("edit.rotate", "Rotate", "Rotate the active SLD selection 90 degrees clockwise.", shortcut="R", icon_id="rotate", category="edit", scope="sld", metadata={"editor_type": "sld"}),
    ActionDefinition("edit.rotate_ccw", "Rotate Counter-clockwise", "Rotate the active SLD selection 90 degrees counter-clockwise.", shortcut="Shift+R", icon_id="rotate_ccw", category="edit", scope="sld", metadata={"editor_type": "sld"}),
    ActionDefinition("sld.rotate_symbol_cw", "Rotate Symbol Clockwise", "Rotate the selected SLD symbol 90 degrees clockwise.", icon_id="rotate", shortcut="E", category="edit", scope="sld", metadata={"editor_type": "sld"}),
    ActionDefinition("sld.rotate_symbol_ccw", "Rotate Symbol Counter-clockwise", "Rotate the selected SLD symbol 90 degrees counter-clockwise.", icon_id="rotate_ccw", shortcut="Q", category="edit", scope="sld", metadata={"editor_type": "sld"}),
    ActionDefinition("edit.mirror_horizontal", "Mirror H", "Mirror selected symbols horizontally.", icon_id="mirror_horizontal", category="edit"),
    ActionDefinition("edit.mirror_vertical", "Mirror V", "Mirror selected symbols vertically.", icon_id="mirror_vertical", category="edit"),
    ActionDefinition("network.commit_draft", "Commit Network", "Commit the active DraftNetwork.", shortcut="Ctrl+Shift+Enter", icon_id="commit", category="project"),
    ActionDefinition("view.sld_workspace", "SLD", "Activate the SLD workspace.", icon_id="sld", category="workspace"),
    ActionDefinition("view.control_workspace", "Control", "Activate the Control workspace.", icon_id="control", category="workspace"),
    ActionDefinition("view.protection_workspace", "Protection", "Activate the Protection workspace.", icon_id="protection", category="workspace"),
    ActionDefinition("view.study_workspace", "Study", "Activate the Study workspace.", icon_id="studies", category="workspace"),
    ActionDefinition("view.libraries_workspace", "Libraries", "Browse canonical equipment and model definitions.", icon_id="libraries", category="workspace"),
    ActionDefinition("view.topology", "Topology", "Show the topology projection.", icon_id="topology", category="workspace"),
    ActionDefinition("view.map", "Map", "Show persisted SLD geometry.", icon_id="map", category="workspace"),
    ActionDefinition("view.reports", "Reports", "Show published study results.", icon_id="reports", category="workspace"),
    ActionDefinition("view.maximize_editor", "Maximize Editor", "Maximize or restore the active workspace editor.", shortcut="Ctrl+Space", icon_id="maximize", category="view"),
    ActionDefinition("window.reset_workspace_layout", "Reset Workspace Layout", "Restore the active workspace to its canonical layout and clear its saved presentation overrides.", icon_id="reset_layout", category="window", scope="workspace"),
    ActionDefinition("view.toggle_explorer", "Explorer", "Show or hide the explorer when available in the active workspace.", icon_id="explorer", category="view", checkable=True),
    ActionDefinition("view.toggle_tool_shelf", "Tool Shelf", "Show or hide the engineering tool shelf in the active workspace.", icon_id="tool_shelf", category="view", checkable=True),
    ActionDefinition("view.toggle_elements", "Elements", "Show or hide the SLD element list at the bottom of the drawing workspace.", icon_id="elements", category="view", checkable=True),
    ActionDefinition("view.layers", "SLD Layers", "Open the SLD layer manager.", icon_id="layers", category="view"),
    ActionDefinition("view.toggle_inspector", "Inspector", "Show or hide the inspector in the active workspace.", icon_id="inspector", category="view", checkable=True),
    ActionDefinition("view.toggle_messages", "Messages", "Show or hide messages and diagnostics in the active workspace.", icon_id="messages", category="view", checkable=True),
    ActionDefinition("view.toggle_tool_settings", "Tool Settings", "Show or hide contextual tool settings in the active workspace.", icon_id="tool_settings", category="view", checkable=True),
    ActionDefinition("view.equipment_browser", "Equipment Browser", "Open the equipment browser.", icon_id="equipment_browser", category="workspace"),
    ActionDefinition("control.panel", "Control Workspace", "Activate the Control workspace.", category="workspace"),
    ActionDefinition("protection.panel", "Protection Workspace", "Activate the Protection workspace.", category="workspace"),
    ActionDefinition("study.cases", "Study Cases", "Open Study Cases.", icon_id="studies", category="study"),
    ActionDefinition("help.command_palette", "Command Palette", "Search and run canonical GridForge actions.", shortcut="Ctrl+K", icon_id="command_palette", category="help"),
    ActionDefinition("help.getting_started", "Getting Started", "Open the guided electrical engineering workflow.", icon_id="getting_started", category="help"),
    ActionDefinition("help.about", "About GridForge", "About GridForge V2.", icon_id="about", category="help"),
    ActionDefinition("help.recovery_artifacts", "Recovery Artifact Evidence…", "Inspect and manage volatile recovery evidence without applying it.", icon_id="recovery", category="help"),
)


def surface_action_definitions() -> tuple[ActionDefinition, ...]:
    """Return canonical metadata for non-tool application surface actions."""
    return _SURFACE_ACTIONS


def build_action_definitions(tool_definitions: Iterable[ToolDefinition] = ()) -> tuple[ActionDefinition, ...]:
    """Build immutable action metadata, scoped to each declared editor.

    A tool ID is only unique within its editor. Definitions that declare an
    editor therefore receive one canonical "tool.<editor>.<tool_id>" action
    per editor. Editor-agnostic definitions retain the legacy "tool.<id>"
    form for compatibility.

    Repeated definitions for the same action ID are accepted only when their
    resulting metadata is identical. Conflicting definitions are rejected
    instead of silently allowing whichever registry happened to be iterated
    first to determine the visible action.
    """
    result: list[ActionDefinition] = list(_COMMON)
    by_action_id = {item.action_id: item for item in result}
    for definition in tool_definitions:
        if not isinstance(definition, ToolDefinition):
            raise TypeError("tool_definitions must contain ToolDefinition objects.")
        editor_scopes: tuple[str | None, ...] = tuple(definition.editor_types) or (None,)
        for editor_type in editor_scopes:
            action_id = (
                f"tool.{editor_type}.{definition.tool_id}"
                if editor_type is not None
                else f"tool.{definition.tool_id}"
            )
            candidate = ActionDefinition(
                action_id=action_id,
                title=definition.display_name,
                description=definition.description or definition.display_name,
                icon_id=definition.icon_id,
                shortcut=definition.shortcuts[0] if definition.shortcuts else None,
                category=definition.category or "engineering",
                checkable=True,
                scope=editor_type or "editor",
                tool_id=definition.tool_id,
                metadata={
                    "tool_definition": definition.tool_id,
                    "editor_type": editor_type,
                    "editor_types": (editor_type,) if editor_type is not None else (),
                    "capabilities": tuple(definition.capabilities),
                },
            )
            existing = by_action_id.get(action_id)
            if existing is not None:
                if existing != candidate:
                    raise ValueError(
                        f"Conflicting action definitions for {action_id!r}; "
                        "tool metadata must be unique within each editor scope."
                    )
                continue
            result.append(candidate)
            by_action_id[action_id] = candidate
    return tuple(result)


def index_action_definitions(definitions: Iterable[ActionDefinition]) -> Mapping[str, ActionDefinition]:
    values = tuple(definitions)
    result: dict[str, ActionDefinition] = {}
    for definition in values:
        if not isinstance(definition, ActionDefinition):
            raise TypeError("definitions must contain ActionDefinition objects.")
        if definition.action_id in result:
            raise ValueError(f"Duplicate action definition: {definition.action_id!r}")
        result[definition.action_id] = definition
    return MappingProxyType(result)


__all__ = ["build_action_definitions", "index_action_definitions", "surface_action_definitions"]
