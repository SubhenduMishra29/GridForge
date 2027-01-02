# ============================================================
# GridForge V2
# ============================================================
#
# File:
#     ui/main_window.py
#
# Purpose:
#     Main Qt application host.
#
# Author:
#     Subhendu Mishra
#
# Architectural boundary
# ----------------------
#
# MainWindow owns:
#     - Qt window construction;
#     - central application surface hosting;
#     - legacy utility-panel dock mechanics only;
#     - plugin registry reference;
#     - Presentation/UI Controller reference.
#
# MainWindow does NOT own:
#     - WorkspaceDefinition;
#     - WorkspaceLayout;
#     - WorkspaceState;
#     - WorkspaceManager;
#     - WorkspaceController;
#     - WorkspaceRealizer;
#     - Workspace activation;
#     - Workspace construction;
#     - Application/Core state.
#
# Workspace orchestration and the Application read boundary are
# supplied by the Presentation composition boundary. MainWindow
# remains a mechanical Qt host and does not construct Core or
# Application read services.
#
# ============================================================

"""GridForge V2 Main Window.

MainWindow is deliberately a mechanical Qt host.
The supplied central surface is the already-composed shell/root
presentation widget. WorkspaceRealizer translates logical
WorkspaceLayout objects into host operations exposed by this class.
"""

from __future__ import annotations

from typing import Any

from ui.core.qt import (
    QAction,
    QActionGroup,
    QMenu,
    QKeySequence,
    QDockWidget,
    QLabel,
    QMainWindow,
    QStyle,
    QToolBar,
    QSize,
    Qt,
    QWidget,
)

from ui.core.controller import Controller
from ui.plugins.plugin_registry import PluginRegistry

from collections.abc import Callable, Mapping
from types import MappingProxyType
from threading import Lock


def _freeze_diagnostic_value(value: object) -> object:
    """Recursively detach and freeze values exposed by shutdown diagnostics."""
    if isinstance(value, Mapping):
        return MappingProxyType({
            key: _freeze_diagnostic_value(item)
            for key, item in value.items()
        })
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_diagnostic_value(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(_freeze_diagnostic_value(item) for item in value)
    return value


class MainWindow(QMainWindow):
    """Main GridForge application window.

    This class provides the host surface required by the UI
    subsystem and WorkspaceRealizer. It never constructs or
    activates a Workspace and does not own Application/Core state.
    """

    WINDOW_TITLE = "GridForge V2"
    WINDOW_MINIMUM_WIDTH = 1200
    WINDOW_MINIMUM_HEIGHT = 800
    SHUTDOWN_DIAGNOSTICS_HISTORY_LIMIT = 20

    def __init__(
        self,
        controller: Controller | None = None,
        plugin_registry: PluginRegistry | None = None,
        central_surface: QWidget | None = None,
        parent: QWidget | None = None,
        close_handler: Callable[[], bool] | None = None,
    ) -> None:
        super().__init__(parent)

        self._controller = controller
        self._plugin_registry = plugin_registry
        self._close_handler = close_handler
        self._close_event_in_progress = False

        self._central_widget: QWidget | None = None

        self._initialize_window()
        self._initialize_central_surface(central_surface)
        self._workspace_actions: dict[str, QAction] = {}
        self._workspace_navigation_group: QActionGroup | None = None
        self._workspace_navigation_toolbar: QToolBar | None = None
        self._project_state_label: QLabel | None = None
        self._shutdown_diagnostics_label: QLabel | None = None
        self._shutdown_diagnostics_snapshot: dict[str, object] = {}
        self._shutdown_diagnostics_history: list[dict[str, object]] = []
        self._shutdown_diagnostics_history_pruned_summary: dict[str, object] = {
            "pruned_records": 0,
            "first_pruned_attempt": None,
            "last_pruned_attempt": None,
            "first_pruned_source_revision": None,
            "last_pruned_source_revision": None,
            "incomplete_records": 0,
            "complete_records": 0,
            "recovered_records": 0,
            "superseded_records": 0,
            "superseded_attempt_references": 0,
            "recovered_attempt_references": 0,
        }
        self._shutdown_diagnostics_history_state: Mapping[str, object] = MappingProxyType({
            "attempt": 0,
            "source_revision": 0,
            "snapshot": MappingProxyType({}),
            "history": (),
            "summary": MappingProxyType({
                **self._shutdown_diagnostics_history_pruned_summary,
                "retained_records": 0,
                "history_limit": self.SHUTDOWN_DIAGNOSTICS_HISTORY_LIMIT,
            }),
            "source_revision_gaps": MappingProxyType({
                "count": 0,
                "first": None,
                "last": None,
            }),
        })
        self._shutdown_diagnostics_attempt = 0
        self._shutdown_diagnostics_publish_lock = Lock()
        self._shutdown_diagnostics_publish_in_progress = False
        self._shutdown_diagnostics_source_revision_lock = Lock()
        self._shutdown_diagnostics_source_revision = 0
        self._shutdown_diagnostics_committed_source_revision = 0
        self._workspace_activation_handler: Callable[[str], None] | None = None
        self._contextual_toolbar: QToolBar | None = None
        self._contextual_action_router: Any | None = None
        self._contextual_action_ids: dict[str, tuple[str, ...]] = {}
        self._contextual_actions: dict[str, QAction] = {}
        self._active_workspace_id: str | None = None
        self._active_navigation_id: str | None = None
        self._navigation_workspace_ids: dict[str, str] = {}
        self._utility_rail: QToolBar | None = None
        self._utility_rail_action_router: Any | None = None
        self._utility_rail_action_ids: dict[str, tuple[str, ...]] = {}
        self._utility_rail_actions: dict[str, QAction] = {}
        self._project_command_toolbar: QToolBar | None = None
        self._project_command_actions: dict[str, QAction] = {}
        self._modes_menu: QMenu | None = None
        self._study_mode_actions: dict[str, QAction] = {}
        self._edit_mode_action: QAction | None = None
        self._study_mode_menu_action: QAction | None = None
        self._set_workbench_mode_handler: Callable[[str], Any] | None = None
        self._workbench_mode = "edit"

    def configure_engineering_chrome(
        self,
        workspaces: tuple[tuple[str, str], ...],
        *,
        activate_workspace: Callable[[str], None],
        active_workspace_id: str | None = None,
        navigation_workspace_ids: dict[str, str] | None = None,
        set_workbench_mode: Callable[[str], Any] | None = None,
        workbench_mode: str = "edit",
        icon_provider: Callable[[str], Any | None] | None = None,
    ) -> None:
        """Install persistent navigation aliases and project-state chrome.

        Navigation IDs may represent focused surfaces inside a canonical
        workspace (for example Project and Libraries inside the SLD Explorer,
        or Reports inside Studies). The active workspace remains the
        authoritative editor context used by contextual actions.

        The window owns only Qt presentation. Workspace activation and project
        state remain supplied by the composition root.
        """
        if not isinstance(workspaces, tuple) or not workspaces:
            raise ValueError("workspaces must be a non-empty tuple.")
        if not callable(activate_workspace):
            raise TypeError("activate_workspace must be callable.")
        normalized: list[tuple[str, str]] = []
        seen: set[str] = set()
        for item in workspaces:
            if (
                not isinstance(item, tuple)
                or len(item) != 2
                or not all(isinstance(value, str) and value.strip() for value in item)
            ):
                raise ValueError("Each workspace entry must contain a non-empty ID and label.")
            workspace_id, label = item
            if workspace_id in seen:
                raise ValueError(f"Duplicate workspace navigation ID: {workspace_id!r}")
            seen.add(workspace_id)
            normalized.append((workspace_id, label))
        if navigation_workspace_ids is not None and not isinstance(navigation_workspace_ids, dict):
            raise TypeError("navigation_workspace_ids must be a mapping or None.")
        if active_workspace_id is not None and active_workspace_id not in seen and active_workspace_id not in (navigation_workspace_ids or {}).values():
            raise KeyError(f"Unknown active workspace: {active_workspace_id!r}")
        normalized_targets: dict[str, str] = {}
        for navigation_id, target_workspace_id in (navigation_workspace_ids or {}).items():
            if navigation_id not in seen:
                raise KeyError(f"Navigation alias {navigation_id!r} is not configured.")
            if not isinstance(target_workspace_id, str) or not target_workspace_id.strip():
                raise ValueError("Navigation targets must be non-empty workspace IDs.")
            normalized_targets[navigation_id] = target_workspace_id

        if set_workbench_mode is not None and not callable(set_workbench_mode):
            raise TypeError("set_workbench_mode must be callable or None.")
        normalized_mode = str(workbench_mode).strip().lower()
        if normalized_mode not in {"edit", "study"}:
            raise ValueError("workbench_mode must be 'edit' or 'study'.")

        # Consolidate operating-mode selection and discipline navigation into
        # one native Modes menu. Edit Mode never changes the active workspace.
        mode_workspace_ids = {"sld", "control", "protection", "studies"}
        mode_labels = {workspace_id: label for workspace_id, label in normalized if workspace_id in mode_workspace_ids}
        missing_modes = mode_workspace_ids.difference(mode_labels)
        if missing_modes:
            raise KeyError(f"Missing required Study Mode destinations: {tuple(sorted(missing_modes))!r}")
        if self._modes_menu is not None:
            self.menuBar().removeAction(self._modes_menu.menuAction())
            self._modes_menu.deleteLater()
        modes_menu = self.menuBar().addMenu("Modes")
        modes_menu.setObjectName("GridForgeModesMenu")
        modes_menu.setAccessibleName("Application modes")
        study_menu = modes_menu.addMenu("Study Mode")
        study_menu.setObjectName("GridForgeStudyModeMenu")
        study_menu.setAccessibleName("Study Mode workspaces")
        study_group = QActionGroup(self)
        study_group.setExclusive(True)
        study_actions: dict[str, QAction] = {}
        for workspace_id in ("sld", "control", "protection", "studies"):
            action = QAction(mode_labels[workspace_id], self)
            action.setObjectName(f"GridForgeStudyMode_{workspace_id}")
            if icon_provider is not None:
                icon = icon_provider(workspace_id)
                if icon is not None and not icon.isNull():
                    action.setIcon(icon)
            action.setCheckable(True)
            action.setToolTip(f"Open the {mode_labels[workspace_id]} study workspace.")
            action.setStatusTip(f"Switch to the {mode_labels[workspace_id]} study workspace.")
            action.triggered.connect(
                lambda _checked=False, selected_id=workspace_id: self._select_study_workspace(selected_id)
            )
            study_group.addAction(action)
            study_menu.addAction(action)
            study_actions[workspace_id] = action
        edit_action = QAction("Edit Mode", self)
        edit_action.setObjectName("GridForgeEditMode")
        if icon_provider is not None:
            icon = icon_provider("edit")
            if icon is not None and not icon.isNull():
                edit_action.setIcon(icon)
        edit_action.setCheckable(True)
        edit_action.setToolTip("Enable base engineering authoring across SLD, Control and Protection.")
        edit_action.setStatusTip("Switch to Edit Mode without changing the active discipline.")
        edit_action.triggered.connect(lambda _checked=False: self._select_workbench_mode("edit"))
        modes_menu.insertAction(study_menu.menuAction(), edit_action)
        modes_menu.insertSeparator(study_menu.menuAction())
        study_menu.menuAction().setCheckable(True)
        if icon_provider is not None:
            icon = icon_provider("studies")
            if icon is not None and not icon.isNull():
                study_menu.menuAction().setIcon(icon)
        study_menu.menuAction().setToolTip("Study workflows with base engineering data protected from modification.")
        study_menu.menuAction().triggered.connect(
            lambda _checked=False: self._select_workbench_mode("study")
        )
        self._modes_menu = modes_menu
        self._study_mode_actions = study_actions
        self._edit_mode_action = edit_action
        self._study_mode_menu_action = study_menu.menuAction()
        self._set_workbench_mode_handler = set_workbench_mode
        self._workbench_mode = normalized_mode
        self._sync_workbench_mode_menu()
        toolbar_workspaces = tuple(item for item in normalized if item[0] not in mode_workspace_ids)

        if self._workspace_navigation_toolbar is not None:
            self.removeToolBar(self._workspace_navigation_toolbar)
            self._workspace_navigation_toolbar.deleteLater()

        toolbar = QToolBar("Engineering Workspaces", self)
        toolbar.setObjectName("GridForgeEngineeringNavigation")
        toolbar.setAccessibleName("Engineering workspace navigation")
        toolbar.setAccessibleDescription(f"Use Tab to move between focused destinations; Alt+1 through Alt+{len(toolbar_workspaces)} activates the corresponding destination.")
        toolbar.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        toolbar.setIconSize(QSize(14, 14))
        toolbar.setMinimumHeight(29)
        toolbar.setMaximumHeight(32)
        toolbar_layout = toolbar.layout()
        if toolbar_layout is not None:
            toolbar_layout.setSpacing(1)
        group = QActionGroup(self)
        group.setExclusive(True)
        actions: dict[str, QAction] = {}
        self._workspace_activation_handler = activate_workspace
        for navigation_index, (workspace_id, label) in enumerate(toolbar_workspaces, start=1):
            if workspace_id == "project":
                toolbar.addSeparator()
            action = QAction(label, self)
            action.setObjectName(f"GridForgeWorkspace_{workspace_id}")
            if icon_provider is not None:
                icon = icon_provider(workspace_id)
                if icon is not None and not icon.isNull():
                    action.setIcon(icon)
            action.setCheckable(True)
            action.setToolTip(f"Open the {label} workspace (Alt+{navigation_index})")
            action.setStatusTip(f"Open the {label} workspace with Alt+{navigation_index}")
            action.setShortcut(QKeySequence(f"Alt+{navigation_index}"))
            action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
            action.triggered.connect(
                lambda _checked=False, selected_id=workspace_id: self._activate_workspace_from_navigation(selected_id)
            )
            group.addAction(action)
            toolbar.addAction(action)
            navigation_button = toolbar.widgetForAction(action)
            if navigation_button is not None:
                navigation_button.setAccessibleName(f"{label} workspace")
                navigation_button.setAccessibleDescription(
                    f"Activate the {label} workspace. Keyboard shortcut: Alt+{navigation_index}."
                )
                navigation_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            actions[workspace_id] = action

        navigation_buttons = [
            toolbar.widgetForAction(action)
            for action in actions.values()
            if toolbar.widgetForAction(action) is not None
        ]
        for previous, current in zip(navigation_buttons, navigation_buttons[1:]):
            QWidget.setTabOrder(previous, current)
        toolbar.addSeparator()
        state_label = QLabel("No project", toolbar)
        state_label.setObjectName("GridForgeProjectState")
        state_label.setProperty("saveState", "inactive")
        # Keep the state projection readable without allowing a long project
        # name to consume the engineering canvas width.
        state_label.setMinimumWidth(180)
        state_label.setMaximumWidth(360)
        state_label.setWordWrap(False)
        state_label.setAccessibleName("Project, revision and save state")
        state_label.setAccessibleDescription("Read-only active project identity, revision and persistence status.")
        toolbar.addWidget(state_label)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
        self._workspace_navigation_toolbar = toolbar
        self._workspace_navigation_group = group
        self._workspace_actions = actions
        self._project_state_label = state_label
        self._navigation_workspace_ids = normalized_targets
        self._active_navigation_id = None
        self.set_active_workspace(active_workspace_id)

    def configure_project_command_toolbar(
        self,
        action_router: Any,
        action_ids: tuple[str, ...],
        *,
        icon_provider: Callable[[Any], Any | None] | None = None,
    ) -> None:
        """Place frequent project commands beside workspace navigation.

        This is a presentation projection of existing routed actions. It does
        not introduce project command handlers or a second command authority.
        """
        if not callable(getattr(action_router, "dispatch", None)):
            raise TypeError("action_router must expose canonical dispatch().")
        if not isinstance(action_ids, tuple) or not action_ids:
            raise ValueError("action_ids must be a non-empty tuple.")
        if len(set(action_ids)) != len(action_ids):
            raise ValueError("Project command action IDs must be unique.")
        missing = tuple(action_id for action_id in action_ids if not action_router.has(action_id))
        if missing:
            raise KeyError(f"Project commands are not routed: {missing!r}")

        if self._project_command_toolbar is not None:
            self.removeToolBar(self._project_command_toolbar)
            self._project_command_toolbar.deleteLater()

        toolbar = QToolBar("Project Commands", self)
        toolbar.setObjectName("GridForgeProjectCommands")
        toolbar.setAccessibleName("Project commands")
        toolbar.setAccessibleDescription("Save the active project and undo or redo project-level changes.")
        toolbar.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        toolbar.setIconSize(QSize(14, 14))
        toolbar.setMinimumHeight(29)
        toolbar.setMaximumHeight(32)
        toolbar_layout = toolbar.layout()
        if toolbar_layout is not None:
            toolbar_layout.setSpacing(1)

        labels = {
            "project.new": "New",
            "project.open": "Open",
            "project.save": "Save",
            "project.save_as": "Save As",
            "undo_project": "Undo",
            "redo_project": "Redo",
        }
        actions: dict[str, QAction] = {}
        for action_id in action_ids:
            if action_id == "undo_project":
                toolbar.addSeparator()
            definition = action_router.definition(action_id)
            label = labels.get(action_id, definition.title)
            action = QAction(label, self)
            if icon_provider is not None:
                icon = icon_provider(definition)
                if icon is not None and not icon.isNull():
                    action.setIcon(icon)
            action.setObjectName(f"GridForgeProjectCommand_{action_id.replace('.', '_')}")
            action.setToolTip(label)
            action.setStatusTip(definition.description or label)
            # QAction is not a QWidget and PySide6 does not expose the
            # QWidget accessible-name/description setters on it. Its text,
            # tooltip and status tip provide the action metadata; the actual
            # toolbar QToolButton receives the accessible name below.
            action.triggered.connect(lambda _checked=False, selected_id=action_id: action_router.dispatch(selected_id))
            toolbar.addAction(action)
            button = toolbar.widgetForAction(action)
            if button is not None:
                button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly if not action.icon().isNull() else Qt.ToolButtonStyle.ToolButtonTextOnly)
                button.setAccessibleName(label)
                button.setAccessibleDescription(definition.description or label)
                button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            actions[action_id] = action

        # Keep project-level commands at the leading edge of the first
        # workbench row, regardless of whether navigation or project actions
        # were configured first by the composition root. Workspace navigation
        # remains a separate, immediately adjacent group.
        if self._workspace_navigation_toolbar is not None:
            self.insertToolBar(self._workspace_navigation_toolbar, toolbar)
        else:
            self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
        self._project_command_toolbar = toolbar
        self._project_command_actions = actions
        self.refresh_project_command_toolbar(action_router)

    def refresh_project_command_toolbar(self, action_router: Any | None = None) -> None:
        """Refresh project-command availability from the canonical action router."""
        if action_router is None:
            action_router = self._contextual_action_router
        if action_router is None:
            return
        for action_id, action in self._project_command_actions.items():
            visible = not (
                self._workbench_mode == "study"
                and action_id in {"undo_project", "redo_project"}
            )
            action.setVisible(visible)
            if not visible:
                action.setEnabled(False)
                continue
            try:
                action.setEnabled(bool(action_router.is_enabled(action_id)))
            except (KeyError, RuntimeError, TypeError, ValueError):
                action.setEnabled(False)

    def configure_contextual_toolbar(
        self,
        action_router: Any,
        workspace_action_ids: dict[str, tuple[str, ...]],
        *,
        active_workspace_id: str | None = None,
        icon_provider: Callable[[Any], Any | None] | None = None,
    ) -> None:
        """Build the workspace toolbar from canonical routed action definitions."""
        if not callable(getattr(action_router, "dispatch", None)):
            raise TypeError("action_router must expose canonical dispatch().")
        if not isinstance(workspace_action_ids, dict):
            raise TypeError("workspace_action_ids must be a dictionary.")
        normalized: dict[str, tuple[str, ...]] = {}
        for workspace_id, action_ids in workspace_action_ids.items():
            if not isinstance(workspace_id, str) or not workspace_id.strip():
                raise ValueError("Workspace IDs must be non-empty strings.")
            if not isinstance(action_ids, tuple) or any(
                not isinstance(action_id, str) or not action_id.strip()
                for action_id in action_ids
            ):
                raise ValueError("Each workspace action list must be a tuple of action IDs.")
            if len(set(action_ids)) != len(action_ids):
                raise ValueError(f"Duplicate contextual action in {workspace_id!r}.")
            missing = tuple(action_id for action_id in action_ids if not action_router.has(action_id))
            if missing:
                raise KeyError(f"Contextual actions are not routed: {missing!r}")
            normalized[workspace_id] = action_ids

        if self._contextual_toolbar is not None:
            self.removeToolBar(self._contextual_toolbar)
            self._contextual_toolbar.deleteLater()

        toolbar = QToolBar("Workspace Tools", self)
        toolbar.setObjectName("GridForgeContextualToolbar")
        toolbar.setAccessibleName("Workspace contextual actions")
        toolbar.setAccessibleDescription(
            "Actions available in the active engineering workspace. Use Tab to move between actions."
        )
        toolbar.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        # Keep the discipline command row compact and icon-led like the
        # reference workbench. Actions without artwork retain readable text.
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        toolbar.setIconSize(QSize(18, 18))
        toolbar.setMinimumHeight(32)
        toolbar.setMaximumHeight(36)
        toolbar_layout = toolbar.layout()
        if toolbar_layout is not None:
            toolbar_layout.setSpacing(2)
        actions: dict[str, QAction] = {}
        previous_equipment_category: str | None = None
        equipment_group_started = False
        all_ids = tuple(dict.fromkeys(
            action_id
            for action_ids in normalized.values()
            for action_id in action_ids
        ))
        for action_id in all_ids:
            definition = action_router.definition(action_id)
            is_sld_equipment = (
                definition.metadata.get("editor_type") == "sld"
                and definition.tool_id is not None
                and definition.tool_id not in {"select", "move", "wire"}
            )
            if is_sld_equipment:
                category = definition.category or "Engineering"
                if not equipment_group_started:
                    toolbar.addSeparator()
                    equipment_group_started = True
                elif category != previous_equipment_category:
                    toolbar.addSeparator()
                previous_equipment_category = category
            compact_title = {"select":"Select","move":"Move","sld_wire":"Wire","zoom_in":"Zoom +","zoom_out":"Zoom −","fit_view":"Fit","copy":"Copy","paste":"Paste","delete":"Delete","undo":"Undo","redo":"Redo","edit.rotate":"Rotate","edit.rotate_ccw":"Rotate −","sld.rotate_symbol_cw":"Symbol ↻","sld.rotate_symbol_ccw":"Symbol ↺","undo_project":"Undo Project","redo_project":"Redo Project","view.maximize_editor":"Maximize","view.toggle_explorer":"Explorer","view.toggle_inspector":"Inspector","view.toggle_messages":"Messages","view.toggle_tool_settings":"Tool Settings"}.get(action_id, definition.title)
            action = QAction(compact_title, self)
            if icon_provider is not None:
                icon = icon_provider(definition)
                if icon is not None and not icon.isNull():
                    action.setIcon(icon)
            action.setObjectName(f"GridForgeAction_{action_id.replace('.', '_')}")
            action.setProperty("gridforge.category", definition.category)
            action.setProperty("gridforge.editor_type", definition.metadata.get("editor_type"))
            tooltip = definition.description or definition.title
            if is_sld_equipment:
                tooltip = f"{definition.category} · {tooltip}"
            if definition.shortcut:
                tooltip = f"{tooltip} ({definition.shortcut})"
            action.setToolTip(tooltip)
            action.setStatusTip(tooltip)
            action.setCheckable(definition.checkable)
            action.triggered.connect(
                lambda _checked=False, selected_id=action_id: action_router.dispatch(selected_id)
            )
            toolbar.addAction(action)
            action_button = toolbar.widgetForAction(action)
            if action_button is not None:
                action_button.setToolButtonStyle(
                    Qt.ToolButtonStyle.ToolButtonIconOnly
                    if not action.icon().isNull()
                    else Qt.ToolButtonStyle.ToolButtonTextOnly
                )
                action_button.setAutoRaise(True)
                action_button.setMinimumSize(QSize(28, 28))
                action_button.setAccessibleName(definition.title)
                action_button.setAccessibleDescription(definition.description or definition.title)
                action_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            actions[action_id] = action
        contextual_buttons = [
            toolbar.widgetForAction(actions[action_id])
            for action_id in all_ids
            if toolbar.widgetForAction(actions[action_id]) is not None
        ]
        for previous, current in zip(contextual_buttons, contextual_buttons[1:]):
            QWidget.setTabOrder(previous, current)
        # Keep the application/tool + workspace-navigation strip on row one;
        # place the active discipline command strip on row two.
        self.addToolBarBreak(Qt.ToolBarArea.TopToolBarArea)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
        self._contextual_toolbar = toolbar
        self._contextual_action_router = action_router
        self._contextual_action_ids = normalized
        self._contextual_actions = actions
        self.set_active_workspace(active_workspace_id)

    def configure_utility_rail(
        self,
        action_router: Any,
        workspace_action_ids: dict[str, tuple[str, ...]],
        *,
        active_workspace_id: str | None = None,
        icon_provider: Callable[[Any], Any | None] | None = None,
    ) -> None:
        """Install a compact right-side rail backed by canonical routed actions.

        The rail owns only Qt presentation. It reuses the same action IDs and
        router as the contextual toolbar; it does not create command handlers,
        workspace state or a second action authority.
        """
        if not callable(getattr(action_router, "dispatch", None)):
            raise TypeError("action_router must expose canonical dispatch().")
        if not isinstance(workspace_action_ids, dict):
            raise TypeError("workspace_action_ids must be a dictionary.")
        # Prefer native Qt standard artwork for common navigation/panel
        # actions; retain compact text fallbacks where no suitable symbol exists.
        standard_icons = {
            "view.maximize_editor": QStyle.StandardPixmap.SP_TitleBarMaxButton,
            "view.toggle_explorer": QStyle.StandardPixmap.SP_DirOpenIcon,
            "view.toggle_tool_shelf": QStyle.StandardPixmap.SP_FileDialogListView,
            "view.toggle_elements": QStyle.StandardPixmap.SP_FileDialogContentsView,
            "view.toggle_inspector": QStyle.StandardPixmap.SP_FileDialogInfoView,
            "view.toggle_messages": QStyle.StandardPixmap.SP_MessageBoxInformation,
            "view.toggle_tool_settings": QStyle.StandardPixmap.SP_ComputerIcon,
        }
        glyphs = {
            "zoom_in": "+",
            "zoom_out": "−",
            "fit_view": "Fit",
            "view.maximize_editor": "Max",
            "view.toggle_explorer": "Exp",
            "view.toggle_tool_shelf": "Tool",
            "view.toggle_elements": "Elm",
            "view.toggle_inspector": "Ins",
            "view.toggle_messages": "Msg",
            "view.toggle_tool_settings": "Set",
        }
        normalized: dict[str, tuple[str, ...]] = {}
        for workspace_id, action_ids in workspace_action_ids.items():
            if not isinstance(workspace_id, str) or not workspace_id.strip():
                raise ValueError("Workspace IDs must be non-empty strings.")
            if not isinstance(action_ids, tuple) or any(
                not isinstance(action_id, str) or not action_id.strip()
                for action_id in action_ids
            ):
                raise ValueError("Each utility-rail action list must be a tuple of action IDs.")
            if len(set(action_ids)) != len(action_ids):
                raise ValueError(f"Duplicate utility-rail action in {workspace_id!r}.")
            missing = tuple(action_id for action_id in action_ids if not action_router.has(action_id))
            if missing:
                raise KeyError(f"Utility-rail actions are not routed: {missing!r}")
            normalized[workspace_id] = action_ids

        if self._utility_rail is not None:
            self.removeToolBar(self._utility_rail)
            self._utility_rail.deleteLater()

        toolbar = QToolBar("Engineering Utilities", self)
        toolbar.setObjectName("GridForgeEngineeringUtilityRail")
        toolbar.setAccessibleName("Engineering utility rail")
        toolbar.setAccessibleDescription(
            "Compact view and navigation actions for the active engineering workspace."
        )
        toolbar.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        toolbar.setIconSize(QSize(22, 22))
        toolbar.setMinimumWidth(42)
        toolbar.setMaximumWidth(48)

        actions: dict[str, QAction] = {}
        all_ids = tuple(dict.fromkeys(
            action_id
            for action_ids in normalized.values()
            for action_id in action_ids
        ))
        for index, action_id in enumerate(all_ids):
            if index in (3,):
                toolbar.addSeparator()
            definition = action_router.definition(action_id)
            action = QAction(glyphs.get(action_id, definition.title[:2]), self)
            icon = icon_provider(definition) if icon_provider is not None else None
            if icon is not None and not icon.isNull():
                action.setIcon(icon)
            elif action_id in standard_icons:
                action.setIcon(self.style().standardIcon(standard_icons[action_id]))
            action.setObjectName(f"GridForgeUtility_{action_id.replace('.', '_')}")
            action.setToolTip(definition.description or definition.title)
            action.setStatusTip(definition.description or definition.title)
            action.setCheckable(definition.checkable)
            action.triggered.connect(
                lambda _checked=False, selected_id=action_id: action_router.dispatch(selected_id)
            )
            toolbar.addAction(action)
            button = toolbar.widgetForAction(action)
            if button is not None:
                button.setToolButtonStyle(
                    Qt.ToolButtonStyle.ToolButtonIconOnly
                    if not action.icon().isNull()
                    else Qt.ToolButtonStyle.ToolButtonTextOnly
                )
                button.setAutoRaise(True)
                button.setMinimumSize(QSize(30, 30))
                button.setAccessibleName(definition.title)
                button.setAccessibleDescription(definition.description or definition.title)
                button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            actions[action_id] = action

        self.addToolBar(Qt.ToolBarArea.RightToolBarArea, toolbar)
        self._utility_rail = toolbar
        self._utility_rail_action_router = action_router
        self._utility_rail_action_ids = normalized
        self._utility_rail_actions = actions
        self._refresh_utility_rail()
        self.set_active_workspace(active_workspace_id)

    def _refresh_utility_rail(self) -> None:
        router = self._utility_rail_action_router
        active_key = self._workspace_action_key(self._utility_rail_action_ids)
        visible_ids = set(self._utility_rail_action_ids.get(active_key or "", ()))
        for action_id, action in self._utility_rail_actions.items():
            visible = action_id in visible_ids
            action.setVisible(visible)
            if not visible:
                continue
            if router is None:
                action.setEnabled(False)
                if action.isCheckable():
                    action.setChecked(False)
                continue
            try:
                action.setEnabled(bool(router.is_enabled(action_id)))
                if action.isCheckable():
                    action.setChecked(bool(router.is_checked(action_id)))
            except (KeyError, RuntimeError, TypeError, ValueError):
                action.setEnabled(False)
                if action.isCheckable():
                    action.setChecked(False)

    def refresh_contextual_toolbar(self) -> None:
        """Re-project enabled and checked states from the canonical action router."""
        self._refresh_contextual_toolbar()

    def _workspace_action_key(
        self,
        action_ids_by_workspace: dict[str, tuple[str, ...]],
    ) -> str | None:
        """Resolve canonical editor IDs and focused-navigation aliases uniformly."""
        active = self._active_workspace_id
        if active in action_ids_by_workspace:
            return active
        return next(
            (
                navigation_id
                for navigation_id, target in self._navigation_workspace_ids.items()
                if target == active and navigation_id in action_ids_by_workspace
            ),
            active,
        )

    def _contextual_workspace_key(self) -> str | None:
        return self._workspace_action_key(self._contextual_action_ids)

    def _refresh_contextual_toolbar(self) -> None:
        router = self._contextual_action_router
        active_key = self._contextual_workspace_key()
        visible_ids = set(self._contextual_action_ids.get(active_key or "", ()))
        read_only_canvas_actions = {
            "select", "sld_select", "control_select", "protection_select",
            "pan", "zoom_in", "zoom_out", "fit_view",
        }
        for action_id, action in self._contextual_actions.items():
            visible = action_id in visible_ids
            if visible:
                try:
                    definition = router.definition(action_id)
                    editor_type = definition.metadata.get("editor_type")
                    is_study_workflow = (
                        editor_type == "study"
                        or action_id.startswith("study.")
                    )
                    if self._workbench_mode == "study":
                        is_selection_tool = (
                            definition.tool_id == "select"
                            and editor_type in {"sld", "control", "protection"}
                        )
                        visible = (
                            action_id in read_only_canvas_actions
                            or is_selection_tool
                            or is_study_workflow
                        )
                    elif is_study_workflow:
                        visible = False
                except (KeyError, RuntimeError, TypeError, ValueError):
                    visible = action_id in read_only_canvas_actions
            action.setVisible(visible)
            if not visible:
                continue
            try:
                action.setEnabled(bool(router.is_enabled(action_id)))
                if action.isCheckable():
                    action.setChecked(bool(router.is_checked(action_id)))
            except (KeyError, RuntimeError, TypeError, ValueError):
                action.setEnabled(False)
                if action.isCheckable():
                    action.setChecked(False)
        self._refresh_utility_rail()
        self.refresh_project_command_toolbar(router)

    def _activate_workspace_from_navigation(self, workspace_id: str) -> None:
        handler = self._workspace_activation_handler
        if handler is None:
            return
        # Do not change the checked navigation item until the composition-owned
        # transition succeeds. A failed activation leaves the previous route
        # and contextual toolbar intact.
        handler(workspace_id)
        self._active_workspace_id = self._navigation_workspace_ids.get(
            workspace_id, workspace_id
        )
        self._active_navigation_id = workspace_id
        self._sync_workspace_navigation()
        self._refresh_contextual_toolbar()
        self._focus_active_workspace_entry()

    def _focus_active_workspace_entry(self) -> None:
        """Move keyboard focus to the active workspace's first available action."""
        toolbar = self._contextual_toolbar
        if toolbar is not None and toolbar.isVisible():
            for action_id in self._contextual_action_ids.get(self._contextual_workspace_key() or "", ()):
                action = self._contextual_actions.get(action_id)
                if action is None or not action.isVisible() or not action.isEnabled():
                    continue
                button = toolbar.widgetForAction(action)
                if button is not None and button.isVisible() and button.isEnabled():
                    button.setFocus(Qt.FocusReason.ShortcutFocusReason)
                    return
        central = self._central_widget
        if central is not None and central.isVisible():
            central.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def _sync_workspace_navigation(self) -> None:
        for candidate_id, action in self._workspace_actions.items():
            action.setChecked(candidate_id == self._active_navigation_id)

    def set_active_workspace(self, workspace_id: str | None) -> None:
        """Reflect the committed editor while retaining a valid focused-surface alias."""
        self._active_workspace_id = workspace_id
        current_navigation = self._active_navigation_id
        if (
            current_navigation is not None
            and self._navigation_workspace_ids.get(current_navigation, current_navigation)
            == workspace_id
        ):
            # A project/library/report surface can be hosted by a canonical
            # discipline editor. Routine project-state refresh must not replace
            # the engineer's selected navigation destination with that editor.
            pass
        elif workspace_id in self._workspace_actions:
            self._active_navigation_id = workspace_id
        elif workspace_id in self._study_mode_actions:
            # Study Mode selection is represented only in the Modes menu.
            # Do not falsely highlight the Project focused-surface shortcut
            # merely because both are hosted by the SLD workspace.
            self._active_navigation_id = None
        else:
            self._active_navigation_id = next(
                (
                    navigation_id
                    for navigation_id, target in self._navigation_workspace_ids.items()
                    if target == workspace_id
                ),
                None,
            )
        self._sync_workspace_navigation()
        self._sync_study_mode_menu()
        self._refresh_contextual_toolbar()

    def _sync_study_mode_menu(self) -> None:
        """Reflect the active canonical workspace in the Study Mode submenu."""
        active = self._active_workspace_id
        for workspace_id, action in self._study_mode_actions.items():
            canonical_target = self._navigation_workspace_ids.get(workspace_id, workspace_id)
            action.setChecked(canonical_target == active)

    def _sync_workbench_mode_menu(self) -> None:
        if self._edit_mode_action is not None:
            self._edit_mode_action.setChecked(self._workbench_mode == "edit")
        if self._study_mode_menu_action is not None:
            self._study_mode_menu_action.setChecked(self._workbench_mode == "study")

    def _select_workbench_mode(self, mode: str) -> None:
        handler = self._set_workbench_mode_handler
        if handler is None:
            return
        previous = self._workbench_mode
        handler(mode)
        self._workbench_mode = mode
        self._sync_workbench_mode_menu()
        self._refresh_contextual_toolbar()
        self.refresh_project_command_toolbar()

    def _select_study_workspace(self, workspace_id: str) -> None:
        handler = self._set_workbench_mode_handler
        previous = self._workbench_mode
        if handler is not None and previous != "study":
            handler("study")
        try:
            self._activate_workspace_from_navigation(workspace_id)
        except Exception:
            if handler is not None and previous != "study":
                handler(previous)
            self._workbench_mode = previous
            self._sync_workbench_mode_menu()
            self._refresh_contextual_toolbar()
            self.refresh_project_command_toolbar()
            raise
        self._workbench_mode = "study"
        self._sync_workbench_mode_menu()
        self._refresh_contextual_toolbar()
        self.refresh_project_command_toolbar()

    def set_workbench_mode_display(self, mode: str) -> None:
        """Refresh Qt projections after the Application changes operating mode."""
        normalized = str(mode).strip().lower()
        if normalized not in {"edit", "study"}:
            raise ValueError("workbench mode must be 'edit' or 'study'.")
        self._workbench_mode = normalized
        self._sync_workbench_mode_menu()
        self._refresh_contextual_toolbar()
        self.refresh_project_command_toolbar()

    def set_workspace_navigation_enabled(
        self,
        workspace_id: str,
        enabled: bool,
        *,
        reason: str | None = None,
    ) -> None:
        """Enable only workspaces with a concrete registered activation route."""
        action = self._workspace_actions.get(workspace_id)
        if action is None:
            raise KeyError(f"Unknown workspace navigation ID: {workspace_id!r}")
        action.setEnabled(bool(enabled))
        if reason:
            action.setToolTip(reason)
        elif enabled:
            action.setToolTip(f"Open the {action.text()} workspace")

    def refresh_engineering_chrome(
        self,
        *,
        project_name: str | None,
        revision: str | int | None,
        dirty: bool,
        project_id: str | None = None,
        active_workspace_id: str | None,
    ) -> None:
        """Refresh the project/revision/save indicator from authoritative state."""
        if self._project_state_label is not None:
            name = project_name.strip() if isinstance(project_name, str) and project_name.strip() else "No project"
            identity = project_id.strip() if isinstance(project_id, str) and project_id.strip() else None
            revision_text = f"Revision: {revision}" if revision is not None else "Revision: —"
            save_text = (
                "No project"
                if name.casefold() == "no project" and identity is None
                else "Unsaved changes" if dirty else "Saved"
            )
            visible_identity = f"ID: {identity[:8]}" if identity else "ID: —"
            visible_revision = f"Rev: {revision}" if revision is not None else "Rev: —"
            self._project_state_label.setText(
                f"{name}  •  {visible_identity}  •  {visible_revision}  •  {save_text}"
            )
            state = (
                "inactive"
                if name.casefold() == "no project" and identity is None
                else "dirty" if dirty else "saved"
            )
            self._project_state_label.setProperty("saveState", state)
            style = self._project_state_label.style()
            style.unpolish(self._project_state_label)
            style.polish(self._project_state_label)
            self._project_state_label.update()
            self._project_state_label.setToolTip(
                f"Project: {name}; Project ID: {identity or 'unavailable'}; "
                f"{revision_text}; {save_text}"
            )
            self._project_state_label.setAccessibleDescription(
                f"Active project {name}; project ID {identity or 'unavailable'}; "
                f"{revision_text}; {save_text}. This is read-only Application lifecycle state."
            )
        self.set_active_workspace(active_workspace_id)
        self.refresh_project_command_toolbar()

    @property
    def controller(self) -> Controller | None:
        """Return the Presentation/UI controller reference."""
        return self._controller

    @property
    def plugin_registry(self) -> PluginRegistry | None:
        """Return the plugin registry reference."""
        return self._plugin_registry

    @property
    def central_surface(self) -> QWidget | None:
        """Return the canonical central presentation surface."""
        return self._central_widget

    def set_close_handler(self, close_handler: Callable[[], bool] | None) -> None:
        """Install the composition-owned project shutdown decision boundary."""
        if close_handler is not None and not callable(close_handler):
            raise TypeError("close_handler must be callable or None.")
        self._close_handler = close_handler

    def closeEvent(self, event: Any) -> None:
        """Resolve project state and complete shell teardown before Qt closes."""
        if self._close_handler is None or self._close_event_in_progress:
            event.ignore()
            return
        self._close_event_in_progress = True
        try:
            if self._close_handler():
                event.accept()
            else:
                event.ignore()
        except BaseException:
            # Qt event callbacks must not leak Python exceptions into the event
            # dispatcher. The composition-owned handler reports the failure;
            # this final guard always keeps a partially torn-down shell open.
            event.ignore()
        finally:
            self._close_event_in_progress = False

    def publish_shutdown_diagnostics(self, snapshot: Mapping[str, object]) -> None:
        """Serialize diagnostics publication and reject overlapping attempts."""
        if not self._shutdown_diagnostics_publish_lock.acquire(blocking=False):
            raise RuntimeError(
                "Shutdown diagnostics publication is already in progress."
            )
        self._shutdown_diagnostics_publish_in_progress = True
        try:
            self._publish_shutdown_diagnostics(snapshot)
        finally:
            self._shutdown_diagnostics_publish_in_progress = False
            self._shutdown_diagnostics_publish_lock.release()

    def reserve_shutdown_diagnostics_source_revision(self) -> int:
        """Reserve an ordering token before collecting a shutdown progress snapshot."""
        with self._shutdown_diagnostics_source_revision_lock:
            self._shutdown_diagnostics_source_revision += 1
            return self._shutdown_diagnostics_source_revision

    @property
    def shutdown_diagnostics_publish_in_progress(self) -> bool:
        """Return whether this window is currently publishing diagnostics."""
        return self._shutdown_diagnostics_publish_in_progress

    def _publish_shutdown_diagnostics(self, snapshot: Mapping[str, object]) -> None:
        """Validate and publish a complete, immutable shutdown diagnostics report."""
        if not isinstance(snapshot, Mapping):
            raise TypeError("shutdown diagnostics snapshot must be a mapping.")

        required = {"status", "lifecycle", "editor_host", "failed_operations"}
        missing = required.difference(snapshot)
        if missing:
            raise ValueError(
                f"shutdown diagnostics snapshot is missing required fields: {tuple(sorted(missing))!r}"
            )

        source_revision = snapshot.get("source_revision")
        if (
            not isinstance(source_revision, int)
            or isinstance(source_revision, bool)
            or source_revision <= 0
        ):
            raise ValueError("shutdown diagnostics source_revision must be a positive integer.")
        with self._shutdown_diagnostics_source_revision_lock:
            reserved_source_revision = self._shutdown_diagnostics_source_revision
            committed_source_revision = self._shutdown_diagnostics_committed_source_revision
            if source_revision > reserved_source_revision:
                raise RuntimeError("Shutdown diagnostics used a source revision that was never reserved.")
            if source_revision <= committed_source_revision:
                raise RuntimeError("A stale or out-of-order shutdown diagnostics snapshot was rejected.")
            previous_gaps = self._shutdown_diagnostics_history_state["source_revision_gaps"]
            previous_gap_count = int(previous_gaps["count"])
            first_gap = previous_gaps["first"]
            last_gap = previous_gaps["last"]
            newly_skipped = source_revision - committed_source_revision - 1
            next_gap_state = {
                "count": previous_gap_count + newly_skipped,
                "first": first_gap if first_gap is not None else (
                    committed_source_revision + 1 if newly_skipped else None
                ),
                "last": source_revision - 1 if newly_skipped else last_gap,
            }

        status = snapshot["status"]
        if status not in {"incomplete", "complete"}:
            raise ValueError("shutdown diagnostics status must be 'incomplete' or 'complete'.")

        def require_mapping(value: object, name: str, fields: set[str]) -> Mapping:
            if not isinstance(value, Mapping):
                raise TypeError(f"shutdown diagnostics {name} must be a mapping.")
            absent = fields.difference(value)
            if absent:
                raise ValueError(
                    f"shutdown diagnostics {name} is missing fields: {tuple(sorted(absent))!r}"
                )
            return value

        def require_bool(value: object, name: str) -> None:
            if not isinstance(value, bool):
                raise TypeError(f"shutdown diagnostics {name} must be a boolean.")

        def require_string(value: object, name: str) -> None:
            if not isinstance(value, str) or not value.strip():
                raise TypeError(f"shutdown diagnostics {name} must be a non-empty string.")

        def require_sequence(value: object, name: str) -> tuple:
            if not isinstance(value, (list, tuple)):
                raise TypeError(f"shutdown diagnostics {name} must be a list or tuple.")
            return tuple(value)

        lifecycle = require_mapping(
            snapshot["lifecycle"],
            "lifecycle",
            {
                "phase", "in_progress", "document_close_pending",
                "workspace_teardown_complete", "cleanup_complete", "complete",
            },
        )
        require_string(lifecycle["phase"], "lifecycle.phase")
        for field in (
            "in_progress", "document_close_pending", "workspace_teardown_complete",
            "cleanup_complete", "complete",
        ):
            require_bool(lifecycle[field], f"lifecycle.{field}")

        editor_host = require_mapping(
            snapshot["editor_host"],
            "editor_host",
            {
                "started", "in_progress", "complete", "registered_editor_ids",
                "editor_teardown_status", "deactivation_retry_steps",
                "removal_completed_steps",
            },
        )
        for field in ("started", "in_progress", "complete"):
            require_bool(editor_host[field], f"editor_host.{field}")

        registered_ids = require_sequence(
            editor_host["registered_editor_ids"], "editor_host.registered_editor_ids"
        )
        for index, editor_id in enumerate(registered_ids):
            require_string(editor_id, f"editor_host.registered_editor_ids[{index}]")

        teardown_status = require_sequence(
            editor_host["editor_teardown_status"], "editor_host.editor_teardown_status"
        )
        for index, item in enumerate(teardown_status):
            pair = require_sequence(item, f"editor_host.editor_teardown_status[{index}]")
            if len(pair) != 2:
                raise ValueError("Each editor teardown status must be an (editor_id, status) pair.")
            require_string(pair[0], f"editor_host.editor_teardown_status[{index}].editor_id")
            if pair[1] is not None and (not isinstance(pair[1], str) or not pair[1].strip()):
                raise TypeError("Editor teardown status values must be non-empty strings or None.")

        for field in ("deactivation_retry_steps", "removal_completed_steps"):
            entries = require_sequence(editor_host[field], f"editor_host.{field}")
            for index, item in enumerate(entries):
                pair = require_sequence(item, f"editor_host.{field}[{index}]")
                if len(pair) != 2:
                    raise ValueError(f"Each {field} entry must be an (editor_id, steps) pair.")
                require_string(pair[0], f"editor_host.{field}[{index}].editor_id")
                steps = require_sequence(pair[1], f"editor_host.{field}[{index}].steps")
                for step_index, step in enumerate(steps):
                    require_string(step, f"editor_host.{field}[{index}].steps[{step_index}]")

        failed_operations = require_sequence(snapshot["failed_operations"], "failed_operations")
        for index, operation in enumerate(failed_operations):
            require_string(operation, f"failed_operations[{index}]")

        # A completed shutdown is terminal for this MainWindow. Reject stale
        # incomplete reports rather than allowing a delayed retry callback to
        # regress the visible status or rewrite recovered history.
        current_status = self._shutdown_diagnostics_history_state["snapshot"].get("status")
        if current_status == "complete" and status != "complete":
            raise RuntimeError(
                "A completed shutdown diagnostics report cannot be regressed."
            )
        if status == "complete":
            if not lifecycle["complete"] or not editor_host["complete"]:
                raise ValueError(
                    "A complete shutdown report requires completed lifecycle and editor-host teardown."
                )
            if failed_operations:
                raise ValueError(
                    "A complete shutdown report cannot contain failed operations."
                )

        # Prepare every state transition locally. No public snapshot, attempt ID,
        # recovery marker or history entry is committed until the status surface
        # has accepted the complete presentation update.
        detached_snapshot = {
            key: dict(value) if isinstance(value, Mapping) else value
            for key, value in snapshot.items()
        }
        detached_snapshot["failed_operations"] = failed_operations
        frozen_snapshot = _freeze_diagnostic_value(detached_snapshot)
        attempt = self._shutdown_diagnostics_attempt + 1
        outcome = status

        next_history = [dict(entry) for entry in self._shutdown_diagnostics_history]
        previous_unresolved = [
            entry for entry in next_history
            if entry.get("status") == "incomplete" and not entry.get("recovered", False)
        ]
        if outcome == "complete":
            recovered_attempts: list[int] = []
            for entry in previous_unresolved:
                recovered_attempts.extend(entry.get("superseded_attempts", ()))
                recovered_attempts.append(int(entry["attempt"]))
                entry["recovered"] = True
                entry["recovered_by_attempt"] = attempt
            recovered_attempts = list(dict.fromkeys(recovered_attempts))
            superseded_attempts: tuple[int, ...] = ()
            superseded_failed_operations: tuple[str, ...] = ()
        else:
            superseded_attempts_list: list[int] = []
            superseded_operations: list[str] = []
            for entry in previous_unresolved:
                superseded_attempts_list.extend(entry.get("superseded_attempts", ()))
                superseded_attempts_list.append(int(entry["attempt"]))
                superseded_operations.extend(entry.get("superseded_failed_operations", ()))
                superseded_operations.extend(entry.get("snapshot", {}).get("failed_operations", ()))
                entry["superseded"] = True
            superseded_attempts = tuple(dict.fromkeys(superseded_attempts_list))
            superseded_failed_operations = tuple(dict.fromkeys(superseded_operations))
            recovered_attempts = []
        next_history.append({
            "attempt": attempt,
            "source_revision": source_revision,
            "source_revision_gap_count": next_gap_state["count"],
            "first_source_revision_gap": next_gap_state["first"],
            "last_source_revision_gap": next_gap_state["last"],
            "status": outcome,
            "recovered": False,
            "superseded": False,
            "superseded_attempts": superseded_attempts,
            "superseded_failed_operations": superseded_failed_operations,
            "recovered_attempts": tuple(recovered_attempts),
            "snapshot": frozen_snapshot,
        })
        # Fold evicted records into a bounded aggregate before pruning. The
        # aggregate stores counts and boundary IDs, not a second attempt ledger.
        next_pruned_summary = dict(self._shutdown_diagnostics_history_pruned_summary)
        excess = len(next_history) - self.SHUTDOWN_DIAGNOSTICS_HISTORY_LIMIT
        if excess > 0:
            evicted = next_history[:excess]
            for entry in evicted:
                evicted_attempt = int(entry["attempt"])
                evicted_source_revision = int(entry["source_revision"])
                if next_pruned_summary["first_pruned_source_revision"] is None:
                    next_pruned_summary["first_pruned_source_revision"] = evicted_source_revision
                next_pruned_summary["last_pruned_source_revision"] = evicted_source_revision
                next_pruned_summary["pruned_records"] = int(next_pruned_summary["pruned_records"]) + 1
                if next_pruned_summary["first_pruned_attempt"] is None:
                    next_pruned_summary["first_pruned_attempt"] = evicted_attempt
                next_pruned_summary["last_pruned_attempt"] = evicted_attempt
                status_key = "incomplete_records" if entry.get("status") == "incomplete" else "complete_records"
                next_pruned_summary[status_key] = int(next_pruned_summary[status_key]) + 1
                if entry.get("recovered", False):
                    next_pruned_summary["recovered_records"] = int(next_pruned_summary["recovered_records"]) + 1
                if entry.get("superseded", False):
                    next_pruned_summary["superseded_records"] = int(next_pruned_summary["superseded_records"]) + 1
                next_pruned_summary["superseded_attempt_references"] = (
                    int(next_pruned_summary["superseded_attempt_references"])
                    + len(entry.get("superseded_attempts", ()))
                )
                next_pruned_summary["recovered_attempt_references"] = (
                    int(next_pruned_summary["recovered_attempt_references"])
                    + len(entry.get("recovered_attempts", ()))
                )
            del next_history[:excess]

        # Validate the staged retained ledger and its eviction aggregate as one
        # coherent view before any Qt presentation or public state is changed.
        if len(next_history) > self.SHUTDOWN_DIAGNOSTICS_HISTORY_LIMIT:
            raise RuntimeError("Shutdown diagnostics history exceeds its configured bound.")
        retained_attempts = [int(entry["attempt"]) for entry in next_history]
        retained_source_revisions = [entry.get("source_revision") for entry in next_history]
        if (
            any(
                not isinstance(value, int) or isinstance(value, bool) or value <= 0
                for value in retained_source_revisions
            )
            or retained_source_revisions != sorted(set(retained_source_revisions))
            or (retained_source_revisions and retained_source_revisions[-1] != source_revision)
            or any(
                entry.get("snapshot", {}).get("source_revision") != entry.get("source_revision")
                for entry in next_history
            )
        ):
            raise RuntimeError("Shutdown diagnostics retained source-revision provenance is inconsistent.")
        if frozen_snapshot.get("source_revision") != source_revision:
            raise RuntimeError("Shutdown diagnostics latest snapshot source revision is inconsistent.")
        gap_count = next_gap_state["count"]
        first_gap = next_gap_state["first"]
        last_gap = next_gap_state["last"]
        if (
            not isinstance(gap_count, int)
            or isinstance(gap_count, bool)
            or gap_count < 0
            or (
                gap_count == 0
                and (first_gap is not None or last_gap is not None)
            )
            or (
                gap_count > 0
                and (
                    not isinstance(first_gap, int)
                    or isinstance(first_gap, bool)
                    or not isinstance(last_gap, int)
                    or isinstance(last_gap, bool)
                    or first_gap <= 0
                    or last_gap < first_gap
                    or last_gap >= source_revision
                    or gap_count > last_gap - first_gap + 1
                )
            )
        ):
            raise RuntimeError("Shutdown diagnostics source-revision gap provenance is invalid.")
        previous_gap_count = -1
        for entry in next_history:
            entry_gap_count = entry.get("source_revision_gap_count")
            entry_first_gap = entry.get("first_source_revision_gap")
            entry_last_gap = entry.get("last_source_revision_gap")
            if (
                not isinstance(entry_gap_count, int)
                or isinstance(entry_gap_count, bool)
                or entry_gap_count < previous_gap_count
                or entry_gap_count < 0
                or (
                    entry_gap_count == 0
                    and (entry_first_gap is not None or entry_last_gap is not None)
                )
                or (
                    entry_gap_count > 0
                    and (
                        not isinstance(entry_first_gap, int)
                        or isinstance(entry_first_gap, bool)
                        or not isinstance(entry_last_gap, int)
                        or isinstance(entry_last_gap, bool)
                        or entry_first_gap <= 0
                        or entry_last_gap < entry_first_gap
                        or entry_last_gap >= entry["source_revision"]
                        or entry_gap_count > entry_last_gap - entry_first_gap + 1
                    )
                )
            ):
                raise RuntimeError("Shutdown diagnostics history has inconsistent source-revision gap provenance.")
            previous_gap_count = entry_gap_count
        if (
            next_history[-1]["source_revision_gap_count"] != gap_count
            or next_history[-1]["first_source_revision_gap"] != first_gap
            or next_history[-1]["last_source_revision_gap"] != last_gap
        ):
            raise RuntimeError("Latest shutdown diagnostics history does not match the staged source-revision gap state.")
        if (
            any(value <= 0 for value in retained_attempts)
            or retained_attempts != sorted(set(retained_attempts))
            or (retained_attempts and retained_attempts[-1] != attempt)
        ):
            raise RuntimeError("Shutdown diagnostics retained attempt order is inconsistent.")
        for entry in next_history:
            entry_attempt = int(entry["attempt"])
            for field in ("superseded_attempts", "recovered_attempts"):
                references = tuple(entry.get(field, ()))
                if len(references) != len(set(references)):
                    raise RuntimeError(f"Shutdown diagnostics {field} contains duplicate attempt IDs.")
                if any(
                    not isinstance(reference, int)
                    or isinstance(reference, bool)
                    or reference <= 0
                    or reference >= entry_attempt
                    for reference in references
                ):
                    raise RuntimeError(f"Shutdown diagnostics {field} contains an invalid attempt ID.")
                for reference in references:
                    retained_entry = next(
                        (item for item in next_history if int(item["attempt"]) == reference),
                        None,
                    )
                    if retained_entry is not None:
                        expected_flag = "superseded" if field == "superseded_attempts" else "recovered"
                        if not retained_entry.get(expected_flag, False):
                            raise RuntimeError(
                                f"Shutdown diagnostics {field} disagrees with retained attempt {reference}."
                            )

        summary_fields = (
            "pruned_records", "incomplete_records", "complete_records",
            "recovered_records", "superseded_records",
            "superseded_attempt_references", "recovered_attempt_references",
        )
        for field in summary_fields:
            value = next_pruned_summary.get(field)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise RuntimeError(f"Shutdown diagnostics eviction summary has an invalid {field} count.")
        if (
            next_pruned_summary["incomplete_records"]
            + next_pruned_summary["complete_records"]
            != next_pruned_summary["pruned_records"]
            or next_pruned_summary["recovered_records"] > next_pruned_summary["incomplete_records"]
            or next_pruned_summary["superseded_records"] > next_pruned_summary["incomplete_records"]
        ):
            raise RuntimeError("Shutdown diagnostics eviction outcome counts are inconsistent.")
        first_pruned = next_pruned_summary.get("first_pruned_attempt")
        last_pruned = next_pruned_summary.get("last_pruned_attempt")
        first_pruned_source_revision = next_pruned_summary.get("first_pruned_source_revision")
        last_pruned_source_revision = next_pruned_summary.get("last_pruned_source_revision")
        if next_pruned_summary["pruned_records"] == 0:
            if (
                first_pruned is not None or last_pruned is not None
                or first_pruned_source_revision is not None
                or last_pruned_source_revision is not None
            ):
                raise RuntimeError("Empty shutdown diagnostics eviction summary has attempt or source-revision boundaries.")
        elif (
            not isinstance(first_pruned_source_revision, int)
            or isinstance(first_pruned_source_revision, bool)
            or not isinstance(last_pruned_source_revision, int)
            or isinstance(last_pruned_source_revision, bool)
            or first_pruned_source_revision <= 0
            or last_pruned_source_revision < first_pruned_source_revision
            or (
                retained_source_revisions
                and last_pruned_source_revision >= retained_source_revisions[0]
            )
            or last_pruned_source_revision >= source_revision
        ):
            raise RuntimeError("Shutdown diagnostics eviction source-revision boundaries conflict with retained history.")
        if next_pruned_summary["pruned_records"] == 0:
            pass
        elif (
            not isinstance(first_pruned, int)
            or isinstance(first_pruned, bool)
            or not isinstance(last_pruned, int)
            or isinstance(last_pruned, bool)
            or first_pruned <= 0
            or last_pruned < first_pruned
            or (retained_attempts and last_pruned >= retained_attempts[0])
        ):
            raise RuntimeError("Shutdown diagnostics eviction boundaries conflict with retained history.")

        lifecycle_phase = lifecycle["phase"]
        pending_editors = registered_ids
        failures = tuple(
            f"{editor_id} ({editor_status or 'pending'})"
            for editor_id, editor_status in teardown_status
        )
        if outcome == "complete":
            summary = f"Shutdown complete — attempt {attempt}"
            if any(entry.get("recovered_by_attempt") == attempt for entry in next_history):
                summary += "; previous failures recovered"
            description = "Application shutdown completed successfully. "
        else:
            summary = f"Shutdown incomplete — attempt {attempt}; lifecycle: {lifecycle_phase}; editors pending: {len(pending_editors)}"
            if failed_operations:
                summary += "; failed operations: " + ", ".join(failed_operations)
            if failures:
                summary += "; " + ", ".join(failures)
            description = "Application shutdown remains incomplete. "
        accessible_description = (
            description
            + f"Lifecycle state: {lifecycle_phase}. "
            + f"Registered editors awaiting teardown: {', '.join(pending_editors) or 'none'}. "
            + f"Failed operations: {', '.join(failed_operations) or 'none'}. "
            + f"Editor teardown states: {', '.join(failures) or 'none reported'}."
        )

        # Allocate the complete immutable public state before touching Qt.
        # This keeps publication failure-atomic even if snapshot construction fails.
        committed_history = tuple(
            MappingProxyType({
                "attempt": entry["attempt"],
                "source_revision": entry["source_revision"],
                "source_revision_gap_count": entry["source_revision_gap_count"],
                "first_source_revision_gap": entry["first_source_revision_gap"],
                "last_source_revision_gap": entry["last_source_revision_gap"],
                "status": entry["status"],
                "recovered": entry["recovered"],
                "recovered_by_attempt": entry.get("recovered_by_attempt"),
                "superseded": entry.get("superseded", False),
                "superseded_attempts": tuple(entry.get("superseded_attempts", ())),
                "superseded_failed_operations": tuple(entry.get("superseded_failed_operations", ())),
                "recovered_attempts": tuple(entry.get("recovered_attempts", ())),
                "snapshot": entry["snapshot"],
            })
            for entry in next_history
        )
        committed_summary = MappingProxyType({
            **next_pruned_summary,
            "retained_records": len(next_history),
            "history_limit": self.SHUTDOWN_DIAGNOSTICS_HISTORY_LIMIT,
        })
        next_history_state = MappingProxyType({
            "attempt": attempt,
            "source_revision": source_revision,
            "snapshot": frozen_snapshot,
            "history": committed_history,
            "summary": committed_summary,
            "source_revision_gaps": MappingProxyType(dict(next_gap_state)),
        })

        label = self._shutdown_diagnostics_label
        created_label = label is None
        if label is None:
            label = QLabel(self)
        previous_text = label.text() if not created_label else ""
        previous_description = label.accessibleDescription() if not created_label else ""
        previous_visibility = label.isVisible() if not created_label else False
        attached = False
        try:
            if created_label:
                label.setObjectName("GridForgeShutdownDiagnostics")
                label.setAccessibleName("Application shutdown diagnostics")
                label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            label.setText(summary)
            label.setAccessibleDescription(accessible_description)
            if created_label:
                # Treat insertion as attempted before entering Qt: an exception
                # may occur after the status bar has partially adopted the label.
                attached = True
                self.statusBar().addPermanentWidget(label, 1)
            label.setVisible(True)
        except BaseException as presentation_error:
            rollback_errors: list[BaseException] = []
            if created_label:
                if attached:
                    try:
                        self.statusBar().removeWidget(label)
                    except BaseException as rollback_error:
                        rollback_errors.append(rollback_error)
                try:
                    label.deleteLater()
                except BaseException as rollback_error:
                    rollback_errors.append(rollback_error)
            else:
                for rollback in (
                    lambda: label.setText(previous_text),
                    lambda: label.setAccessibleDescription(previous_description),
                    lambda: label.setVisible(previous_visibility),
                ):
                    try:
                        rollback()
                    except BaseException as rollback_error:
                        rollback_errors.append(rollback_error)
            for rollback_error in rollback_errors:
                try:
                    presentation_error.add_note(
                        f"Shutdown diagnostics presentation rollback also failed: {rollback_error!r}"
                    )
                except BaseException:
                    pass
            raise

        # Commit only after the presentation update has completed. All
        # immutable projections were staged before the Qt mutation.
        self._shutdown_diagnostics_label = label
        self._shutdown_diagnostics_snapshot = frozen_snapshot
        self._shutdown_diagnostics_attempt = attempt
        self._shutdown_diagnostics_history = next_history
        self._shutdown_diagnostics_history_pruned_summary = next_pruned_summary
        with self._shutdown_diagnostics_source_revision_lock:
            self._shutdown_diagnostics_committed_source_revision = source_revision
            # One reference swap publishes history and gap provenance together.
            self._shutdown_diagnostics_history_state = next_history_state

    @property
    def shutdown_diagnostics(self) -> Mapping[str, object]:
        """Return the latest diagnostics from the same committed history snapshot."""
        return self._shutdown_diagnostics_history_state["snapshot"]

    @property
    def shutdown_diagnostics_history_state(self) -> Mapping[str, object]:
        """Return history and eviction provenance from one committed attempt."""
        return self._shutdown_diagnostics_history_state

    @property
    def shutdown_diagnostics_source_revision_gaps(self) -> Mapping[str, object]:
        """Return the bounded aggregate of allocated revisions skipped by failed reports."""
        return self._shutdown_diagnostics_history_state["source_revision_gaps"]

    @property
    def shutdown_diagnostics_history_summary(self) -> Mapping[str, object]:
        """Return eviction provenance from the latest committed history revision."""
        return self._shutdown_diagnostics_history_state["summary"]

    @property
    def shutdown_diagnostics_history(self) -> tuple[Mapping[str, object], ...]:
        """Return immutable reports from the latest committed history revision."""
        return self._shutdown_diagnostics_history_state["history"]

    def _initialize_window(self) -> None:
        """Initialize basic Qt window properties."""
        self.setWindowTitle(self.WINDOW_TITLE)
        self.setMinimumSize(
            self.WINDOW_MINIMUM_WIDTH,
            self.WINDOW_MINIMUM_HEIGHT,
        )

    def _initialize_central_surface(
        self,
        central_surface: QWidget | None,
    ) -> None:
        """Install the already-composed shell/root presentation surface."""
        if central_surface is None:
            raise ValueError(
                "MainWindow requires the canonical shell/root composition widget."
            )
        if not isinstance(central_surface, QWidget):
            raise TypeError("central_surface must be a QWidget.")

        self._central_widget = central_surface
        self.setCentralWidget(central_surface)

    # ========================================================
    # Mechanical Dock Host Contract
    # ========================================================

    def add_dock_widget(
        self,
        area: Qt.DockWidgetArea,
        dock: QDockWidget,
    ) -> None:
        """Host an already-created dock widget in a Qt dock area."""
        self.addDockWidget(area, dock)

    def remove_dock_widget(
        self,
        dock: QDockWidget,
    ) -> None:
        """Remove a dock widget from the Qt host."""
        self.removeDockWidget(dock)

    def set_dock_visible(
        self,
        dock: QDockWidget,
        visible: bool,
    ) -> None:
        """Set dock visibility without owning workspace policy."""
        dock.setVisible(visible)

    def set_dock_floating(
        self,
        dock: QDockWidget,
        floating: bool,
    ) -> None:
        """Set the Qt floating state of an existing dock."""
        dock.setFloating(floating)

    def tabify_dock_widgets(
        self,
        first: QDockWidget,
        second: QDockWidget,
    ) -> None:
        """Tabify two existing docks through the Qt host API."""
        self.tabifyDockWidget(first, second)

    def resize_docks(
        self,
        docks: list[QDockWidget],
        sizes: list[int],
        orientation: Qt.Orientation,
    ) -> None:
        """Apply user-resizable default dock proportions through the Qt host."""
        if len(docks) != len(sizes):
            raise ValueError("docks and sizes must have equal lengths.")
        self.resizeDocks(docks, sizes, orientation)


__all__ = ["MainWindow"]
