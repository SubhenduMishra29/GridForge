"""First-class Control/Ladder engineering workspace.

Author: Subhendu Mishra

The workspace owns UI selection/tool state only. Persistent Control state is
projected from the Application read model and mutated only by Application
commands.
"""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from core.application.commands.control_commands import (
    AddLadderRung,
    DisconnectControlSignals,
    MoveLadderRung,
    RemoveControlComponent,
    RemoveLadderRung,
    SetLadderRungEnabled,
)
from ui.core.qt import QGraphicsView, QPlainTextEdit, QVBoxLayout, QWidget, Qt
from ui.canvas.control_canvas import ControlCanvas
from .control_tool_palette import ControlToolDescriptor, ControlToolRegistry
from .control_inspector import ControlInspector
from .control_status_bar import ControlStatusBar
from .control_toolbar import ControlToolbar
from .ladder.ladder_interaction import LadderInteraction
from ui.events.control_update_coordinator import ControlUpdateCoordinator
from ui.core.selection_manager import SelectionManager


class _LadderView(QGraphicsView):
    def __init__(self, *, interaction: LadderInteraction, scene: ControlCanvas, parent: QWidget | None = None) -> None:
        super().__init__(scene, parent)
        self.setObjectName("ControlLadderView")
        self._interaction = interaction
        self.setMouseTracking(True)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def mouseMoveEvent(self, event) -> None:
        point = self.mapToScene(event.position().toPoint())
        self._interaction.preview(point.x(), point.y())
        super().mouseMoveEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        scene = self.scene()
        if scene is not None and scene.items():
            self.fitInView(scene.sceneRect(), Qt.KeepAspectRatio)

    def mousePressEvent(self, event) -> None:
        if event.button() == 1:
            point = self.mapToScene(event.position().toPoint())
            if self._interaction.active_tool is not None:
                self._interaction.place(point.x(), point.y())
            else:
                self._interaction.select_at(point.x(), point.y())
            return
        super().mousePressEvent(event)


class ControlWorkspace(QWidget):
    """Engineer-facing Control workspace assembled from one Application boundary."""

    workspace_id = "control"

    def __init__(self, *, application: Any, controller: Any = None, selection_manager: SelectionManager | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if application is None:
            raise ValueError("application is required.")
        self._disposed = False
        self._application = application
        self._controller = controller
        if selection_manager is None:
            raise ValueError("ControlWorkspace requires the canonical SelectionManager.")
        self._selection_manager = selection_manager
        self._canvas = ControlCanvas()
        self._inspector = ControlInspector(application=application)
        self._status = ControlStatusBar()
        self._execution_report = QPlainTextEdit(self)
        self._execution_report.setObjectName("ControlExecutionReport")
        self._execution_report.setReadOnly(True)
        self._execution_report.setPlaceholderText("Control execution results and diagnostics will appear here.")
        self._execution_report.setMaximumHeight(190)
        self._toolbar = ControlToolbar(
            application=application,
            on_add_rung=self._add_rung,
            on_remove_rung=self._remove_selected_rung,
            on_remove_component=self._remove_selected_component,
            on_remove_connection=self._remove_selected_connection,
            on_toggle_rung=self._toggle_selected_rung,
            on_move_rung_up=self._move_selected_rung_up,
            on_move_rung_down=self._move_selected_rung_down,
            on_cancel_tool=self._interaction_cancel,
            on_execute_cycle=self._execute_cycle,
            on_undo_project=self._undo_project,
            on_redo_project=self._redo_project,
        )
        self._interaction = LadderInteraction(
            application=application,
            canvas=self._canvas,
            on_rung_selected=self._on_rung_selected,
            on_component_selected=self._on_component_selected,
            on_connection_selected=self._on_connection_selected,
            on_status=self._status.set_status,
            selection_manager=selection_manager,
        )
        self._tool_registry = ControlToolRegistry.create_default(application=application)
        self._view = _LadderView(interaction=self._interaction, scene=self._canvas)
        self._coordinator = ControlUpdateCoordinator(
            application=application,
            canvas=self._canvas,
            canvas_refresh=self._presentation_refresh,
            history_refresh=self._toolbar.refresh_history_state,
            state_refresh=self._refresh_project_state,
            project_reset=self._reset_project_presentation,
            runtime_reset=self._reset_execution_presentation,
        )
        self._inspector.setMinimumWidth(280)
        self._inspector.setMaximumWidth(420)
        self._view.setMinimumWidth(500)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._toolbar, 0)
        root.addWidget(self._view, 1)
        root.addWidget(self._execution_report, 0)
        root.addWidget(self._status, 0)
        # ControlEditor owns the visible ToolShelf; this workspace retains only
        # registry metadata and activation, not a second tool-presentation widget.

        self.refresh()
        self._selection_manager.selection_state_changed.connect(self._on_canonical_selection)

    @property
    def update_coordinator(self) -> ControlUpdateCoordinator:
        """Return the single coordinator registered with the central UI boundary."""
        return self._coordinator

    @property
    def canvas(self) -> ControlCanvas:
        return self._canvas

    @property
    def selected_rung_id(self) -> str | None:
        return self._interaction.selected_rung_id

    @property
    def active_tool_id(self) -> str | None:
        return getattr(self._interaction.active_tool, "tool_id", None)

    @property
    def editor_canvas(self) -> QWidget:
        """Return the complete Control editor surface, including its toolbar."""
        return self

    @property
    def editor_inspector(self) -> QWidget:
        return self._inspector

    @property
    def editor_status(self) -> QWidget:
        return self._status

    @property
    def tool_definitions(self):
        """Canonical ToolDefinitions supplied to the visible Control ToolShelf."""
        return self._tool_registry.definitions()

    def activate_tool_id(self, tool_id: str) -> None:
        """Activate a Control tool by its canonical ToolDefinition ID."""
        descriptor = next(
            (item for item in self._tool_registry.descriptors() if item.tool_id == str(tool_id)),
            None,
        )
        if descriptor is None:
            raise KeyError(f"Unknown Control tool: {tool_id!r}")
        self._tool_selected(descriptor)

    def refresh(self) -> None:
        self._coordinator.refresh_current()
        self._refresh_project_state()

    def _refresh_project_state(self) -> None:
        """Mirror the canonical Application dirty state after every project event."""
        self._status.set_project_dirty(bool(self._application.is_dirty), active=True)

    def _reset_project_presentation(self) -> None:
        """Drop project-owned transient UI state before binding a new project."""
        self._interaction.clear_project_state()
        self._selection_manager.clear(domain="control.component")
        self._selection_manager.clear(domain="control.connection")
        self._inspector.reset_project_context()

    def _reset_execution_presentation(self) -> None:
        """Discard the displayed runtime outcome when its project/program scope changes."""
        self._status.set_status("Control: Ready")
        self._execution_report.clear()

    def _interaction_cancel(self) -> None:
        self._interaction.cancel()
        self._status.set_status("Control tool cancelled.")

    def _execute_command(self, command: Any, success_message: str) -> None:
        try:
            result = self._application.execute(command)
        except (RuntimeError, ValueError) as exc:
            self._status.set_status(f"Control command rejected: {exc}")
            return
        if getattr(result, "success", True):
            self._status.set_status(success_message)
        else:
            self._status.set_status(
                str(getattr(result, "message", None) or "Control command failed.")
            )
        self._toolbar.refresh_history_state()
        self._refresh_project_state()

    def _undo_project(self) -> None:
        """Undo the latest project-scoped command through Application history."""
        try:
            result = self._application.undo_project()
        except Exception as exc:
            self._status.set_status(f"Control undo failed: {exc}")
        else:
            self._status.set_status(
                str(getattr(result, "message", None))
                if result is not None
                else "No project command is available to undo."
            )
        finally:
            # Undo/redo mutate the canonical Control aggregate through the
            # Application history boundary. Re-project it immediately so the
            # Ladder canvas and inspector never retain the pre-history state.
            try:
                self._coordinator.refresh_current()
            finally:
                self._toolbar.refresh_history_state()
                self._refresh_project_state()

    def _redo_project(self) -> None:
        """Redo the latest project-scoped command through Application history."""
        try:
            result = self._application.redo_project()
        except Exception as exc:
            self._status.set_status(f"Control redo failed: {exc}")
        else:
            self._status.set_status(
                str(getattr(result, "message", None))
                if result is not None
                else "No project command is available to redo."
            )
        finally:
            # Redo re-executes the original immutable command; refresh the
            # same canonical projection used by normal Control updates.
            try:
                self._coordinator.refresh_current()
            finally:
                self._toolbar.refresh_history_state()
                self._refresh_project_state()

    def _add_rung(self) -> None:
        try:
            model = self._application.read_control()
        except RuntimeError as exc:
            self._status.set_status(f"Cannot add a rung: {exc}")
            return
        rung_id = f"ladder-rung-{uuid4().hex[:10]}"
        self._execute_command(
            AddLadderRung(rung_id=rung_id, order=len(model.rungs)),
            f"Created Ladder rung {rung_id}.",
        )

    def _remove_selected_rung(self) -> None:
        rung_id = self._interaction.selected_rung_id
        if rung_id is None:
            self._status.set_status("Select a Ladder rung before removing it.")
            return
        self._execute_command(
            RemoveLadderRung(rung_id=rung_id),
            f"Removed Ladder rung {rung_id}.",
        )

    def _remove_selected_component(self) -> None:
        component_id = self._interaction.selected_component_id
        if component_id is None:
            self._status.set_status("Select a Ladder component before removing it.")
            return
        self._execute_command(
            RemoveControlComponent(component_id=component_id),
            f"Removed Ladder component {component_id}.",
        )

    def _remove_selected_connection(self) -> None:
        identity = self._interaction.selected_connection
        if identity is None:
            self._status.set_status("Select a Control signal connection before removing it.")
            return
        source_component, source_output, target_component, target_input = identity
        try:
            model = self._application.read_control()
        except RuntimeError as exc:
            self._status.set_status(f"Cannot remove connection: {exc}")
            return
        if not any(
            connection.source_component == source_component
            and connection.source_output == source_output
            and connection.target_component == target_component
            and connection.target_input == target_input
            for connection in model.connections
        ):
            self._interaction._select_connection(None)
            self._status.set_status("The selected Control connection no longer exists.")
            return
        self._execute_command(
            DisconnectControlSignals(
                source_component=source_component,
                source_output=source_output,
                target_component=target_component,
                target_input=target_input,
            ),
            f"Disconnected {source_component}.{source_output} from {target_component}.{target_input}.",
        )

    def _toggle_selected_rung(self) -> None:
        rung_id = self._interaction.selected_rung_id
        if rung_id is None:
            self._status.set_status("Select a Ladder rung before changing its state.")
            return
        try:
            model = self._application.read_control()
        except RuntimeError as exc:
            self._status.set_status(f"Cannot change rung state: {exc}")
            return
        rung = next((item for item in model.rungs if item.rung_id == rung_id), None)
        if rung is None:
            self._status.set_status("The selected Ladder rung no longer exists.")
            return
        self._execute_command(
            SetLadderRungEnabled(rung_id=rung_id, enabled=not rung.enabled),
            f"Ladder rung {rung_id} {'enabled' if not rung.enabled else 'disabled'}.",
        )

    def _move_selected_rung_up(self) -> None:
        rung_id = self._interaction.selected_rung_id
        if rung_id is None:
            self._status.set_status("Select a Ladder rung before moving it.")
            return
        try:
            model = self._application.read_control()
        except RuntimeError as exc:
            self._status.set_status(f"Cannot move rung: {exc}")
            return
        rung = next((item for item in model.rungs if item.rung_id == rung_id), None)
        if rung is None:
            self._status.set_status("The selected Ladder rung no longer exists.")
            return
        if rung.order <= 0:
            self._status.set_status("The selected Ladder rung is already first.")
            return
        self._execute_command(
            MoveLadderRung(rung_id=rung_id, order=rung.order - 1),
            f"Moved Ladder rung {rung_id} up.",
        )

    def _move_selected_rung_down(self) -> None:
        rung_id = self._interaction.selected_rung_id
        if rung_id is None:
            self._status.set_status("Select a Ladder rung before moving it.")
            return
        try:
            model = self._application.read_control()
        except RuntimeError as exc:
            self._status.set_status(f"Cannot move rung: {exc}")
            return
        rung = next((item for item in model.rungs if item.rung_id == rung_id), None)
        if rung is None:
            self._status.set_status("The selected Ladder rung no longer exists.")
            return
        if rung.order >= len(model.rungs) - 1:
            self._status.set_status("The selected Ladder rung is already last.")
            return
        self._execute_command(
            MoveLadderRung(rung_id=rung_id, order=rung.order + 1),
            f"Moved Ladder rung {rung_id} down.",
        )

    def _execute_cycle(self) -> None:
        try:
            result = self._application.execute_control_cycle()
        except Exception as exc:
            self._status.set_status(f"Control cycle failed: {exc}")
            details = [f"Cycle could not complete: {type(exc).__name__}: {exc}"]
            diagnostics = getattr(exc, "diagnostics", None)
            if diagnostics is None:
                diagnostic_items = ()
            elif isinstance(diagnostics, (str, bytes)):
                # A single diagnostic string is one message, not an iterable
                # of characters.
                diagnostic_items = (diagnostics,)
            else:
                try:
                    diagnostic_items = tuple(diagnostics)
                except TypeError:
                    diagnostic_items = (diagnostics,)
            for diagnostic in diagnostic_items:
                details.append(f"  {diagnostic}")
            self._execution_report.setPlainText("\n".join(details))
            return

        execution = result.execution
        evaluation = result.evaluation
        self._status.set_status(
            "Control cycle "
            f"t={evaluation.simulation_time:g}: "
            f"{len(execution.executed_decisions)} executed, "
            f"{len(execution.failed_decisions)} failed, "
            f"{len(execution.invalid_decisions)} invalid, "
            f"{len(execution.blocked_decisions)} blocked."
        )
        self._execution_report.setPlainText(self._format_execution_report(result))

    @staticmethod
    def _format_execution_report(result: Any) -> str:
        """Render one immutable cycle result without retaining it as project data."""
        evaluation = result.evaluation
        execution = result.execution
        lines = [f"Control execution report — simulation time {evaluation.simulation_time:g}"]
        lines.append(
            "Physical feedback: Not evaluated — no feedback provider is bound; "
            "successful Application command dispatch is not physical acknowledgement."
        )
        metadata = getattr(evaluation, "metadata", {})
        timestamp_domain = metadata.get("timestamp_domain") if isinstance(metadata, dict) else None
        if isinstance(timestamp_domain, str) and timestamp_domain.strip():
            lines.append(f"Time domain: {timestamp_domain.strip()}")
        categories = (
            ("Executed", execution.executed_decisions),
            ("Failed", execution.failed_decisions),
            ("Invalid", execution.invalid_decisions),
            ("Blocked", execution.blocked_decisions),
            ("Acknowledged", execution.acknowledged_decisions),
            ("Mismatched feedback", execution.mismatched_decisions),
        )
        for title, decisions in categories:
            lines.append(f"\n{title} ({len(decisions)})")
            if not decisions:
                lines.append("  None")
                continue
            for decision in decisions:
                action = getattr(decision.action_type, "value", decision.action_type)
                lines.append(
                    f"  {decision.control_id}: {action} "
                    f"{decision.target_equipment_type} {decision.target_equipment_id}"
                )
                lines.append(f"    Reason: {decision.reason}")
                if decision.triggered_by:
                    lines.append(f"    Triggered by: {decision.triggered_by}")
                if decision.diagnostic:
                    lines.append(f"    Diagnostic: {decision.diagnostic}")

        for title, diagnostics in (
            ("Evaluation diagnostics", result.evaluation_diagnostics),
            ("Execution diagnostics", result.execution_diagnostics),
        ):
            lines.append(f"\n{title} ({len(diagnostics)})")
            lines.extend(f"  {message}" for message in diagnostics)
            if not diagnostics:
                lines.append("  None")

        failures = result.execution_failure_diagnostics
        lines.append(f"\nAttributed failure diagnostics ({len(failures)})")
        lines.extend(f"  {control_id}: {message}" for control_id, message in failures)
        if not failures:
            lines.append("  None")
        return "\n".join(lines)

    def bind_instrumentation_navigator(self, navigator: Any | None) -> None:
        """Bind the composition-root-owned SLD cross-canvas navigation service."""
        self._inspector.bind_instrumentation_navigator(navigator)

    def _presentation_refresh(self) -> None:
        try:
            model = self._application.read_control()
            self._reconcile_selection(model)
            component_id = self._interaction.selected_component_id
            connection = self._interaction.selected_connection
            rung_id = self._interaction.selected_rung_id
            if component_id is not None:
                # Canvas projection replaces graphics items after an Application
                # event. Reapply canonical component selection and refresh its
                # Inspector from the new immutable read model.
                self._on_component_selected(component_id)
            elif connection is not None:
                self._on_connection_selected(connection)
            else:
                self._on_rung_selected(rung_id)
            self._inspector.refresh_wiring_provenance(component_id)
            self._toolbar.set_editing_enabled(True)
            self._status.set_status(
                f"Control: {len(model.rungs)} rung(s), {len(model.components)} component(s)"
            )
        except RuntimeError:
            self._toolbar.set_editing_enabled(False)
            self._interaction.clear_project_state()
            self._canvas.reset_scene()
            self._inspector.show_rung(
                type("_Empty", (), {"rungs": ()})(),
                None,
            )
            self._status.set_project_dirty(False, active=False)
            self._status.set_status("Control: no active project")

    def _reconcile_selection(self, read_model: Any) -> None:
        rung_ids = {r.rung_id for r in read_model.rungs}
        if self._interaction.selected_rung_id not in rung_ids:
            self._interaction._select_rung(None)
        component_ids = {c.component_id for c in read_model.components}
        if self._interaction.selected_component_id not in component_ids:
            self._interaction._select_component(None)
        connection_ids = {
            (
                str(item.source_component), str(item.source_output),
                str(item.target_component), str(item.target_input),
            )
            for item in read_model.connections
        }
        if self._interaction.selected_connection not in connection_ids:
            self._interaction._select_connection(None)

    def _tool_selected(self, descriptor: ControlToolDescriptor) -> None:
        if descriptor.tool_id == "action_binding":
            self._interaction.cancel()
            try:
                model = self._application.read_control()
            except RuntimeError:
                self._status.set_status("Action Binding requires an active project.")
                return
            self._inspector.enter_action_binding_mode(model, self._interaction.selected_component_id)
            self._status.set_status("Action Binding mode: configure the selected logic output in the Inspector.")
            return
        if descriptor.tool_id == "control.interlock":
            self._interaction.cancel()
            self._status.set_status("Control Interlock mode: configure gating in the Inspector.")
            try:
                model = self._application.read_control()
                self._inspector.enter_control_interlock_mode(model, self._interaction.selected_component_id)
            except RuntimeError:
                return
            return
        self._interaction.activate(descriptor)

    def _on_canonical_selection(self, selection_by_domain: object) -> None:
        """Project only Control-owned identities into the Control presentation."""
        if not isinstance(selection_by_domain, dict):
            return
        component_ids = tuple(selection_by_domain.get("control.component", ()))
        connection_ids = tuple(selection_by_domain.get("control.connection", ()))
        try:
            model = self._application.read_control()
        except RuntimeError:
            return

        self._canvas.clear_graphical_selection()
        if component_ids:
            component_id = str(component_ids[-1])
            component = next(
                (item for item in model.components if str(item.component_id) == component_id),
                None,
            )
            if component is None:
                self._interaction._selected_component_id = None
                self._interaction._selected_connection = None
                self._interaction._selected_rung_id = None
                self._on_component_selected(None)
                return
            # Projection only: never write back while observing canonical state.
            self._interaction._selected_component_id = component_id
            self._interaction._selected_connection = None
            self._interaction._selected_rung_id = (
                str(component.rung_id) if component.rung_id is not None else None
            )
            item = self._canvas.find_item_by_object_id(component_id)
            if item is not None:
                item.setSelected(True)
            self._on_component_selected(component_id)
            self._on_rung_selected(self._interaction._selected_rung_id)
            return

        if connection_ids:
            identity = connection_ids[-1]
            if isinstance(identity, tuple) and len(identity) == 4:
                self._interaction._selected_component_id = None
                self._interaction._selected_rung_id = None
                self._interaction._selected_connection = identity
                self._on_connection_selected(identity)
                return

        # Another discipline owns selection: clear only this local projection.
        self._interaction._selected_component_id = None
        self._interaction._selected_connection = None
        self._interaction._selected_rung_id = None
        self._on_component_selected(None)
        self._on_rung_selected(None)

    def _on_rung_selected(self, rung_id: str | None) -> None:
        try:
            model = self._application.read_control()
        except RuntimeError:
            return
        if rung_id is None:
            self._inspector.show_rung(model, None)
            return
        self._inspector.show_rung(model, rung_id)
        self._status.set_status(f"Selected rung: {rung_id}")

    def _on_component_selected(self, component_id: str | None) -> None:
        self._canvas.clear_graphical_selection()
        if component_id is not None:
            item = self._canvas.find_item_by_object_id(component_id)
            if item is not None:
                item.setSelected(True)
        try:
            model = self._application.read_control()
        except RuntimeError:
            return
        self._inspector.show_read_model(model, component_id)

    def _on_connection_selected(self, identity: tuple[str, str, str, str] | None) -> None:
        self._canvas.clear_graphical_selection()
        if identity is None:
            return
        item = next(
            (
                candidate for candidate in self._canvas.items()
                if getattr(candidate, "connection_identity", None) == identity
            ),
            None,
        )
        if item is not None:
            item.setSelected(True)
        self._status.set_status(
            f"Selected connection: {identity[0]}.{identity[1]} -> {identity[2]}.{identity[3]}"
        )
        try:
            model = self._application.read_control()
        except RuntimeError:
            return
        self._inspector.show_connection(model, identity)

    def dispose(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        self.bind_instrumentation_navigator(None)
        try:
            self._selection_manager.selection_state_changed.disconnect(self._on_canonical_selection)
        except (RuntimeError, TypeError):
            pass
        self._interaction.clear_project_state()
        self._coordinator.dispose()


__all__ = ["ControlWorkspace"]
