from __future__ import annotations

from types import SimpleNamespace

from core.application.bootstrap import create_application
from core.application.commands.control_commands import AddControlComponent, AddLadderRung, MoveLadderElement
from core.application.events import ApplicationEvent
from core.network.network import Network
from ui.control.control_toolbar import ControlToolbar
from ui.control.control_workspace import ControlWorkspace
from ui.control.ladder.ladder_geometry import LadderGeometryPolicy
from ui.core.qt import QLabel, QPushButton
from ui.core.selection_manager import SelectionManager


def test_control_workspace_exposes_toolbar_as_part_of_editor_surface(qapp):
    application = create_application(Network())
    workspace = ControlWorkspace(
        application=application,
        selection_manager=SelectionManager(),
    )

    assert workspace.editor_canvas is workspace
    assert workspace.findChild(ControlToolbar, "ControlToolbar") is not None
    assert workspace.layout().count() == 2

    workspace.dispose()


def test_control_cycle_action_fails_closed_without_active_project(qapp):
    application = create_application(Network())
    workspace = ControlWorkspace(
        application=application,
        selection_manager=SelectionManager(),
    )

    workspace._execute_cycle()

    status_label = workspace.editor_status.findChild(QLabel)
    assert status_label is not None
    assert status_label.text().startswith("Control cycle blocked:")
    assert all(not button.isEnabled() for button in workspace.findChildren(QPushButton))

    workspace.dispose()



def test_control_toolbar_actions_dispatch_application_commands(qapp, monkeypatch):
    application = create_application(Network())
    workspace = ControlWorkspace(
        application=application,
        selection_manager=SelectionManager(),
    )
    model = SimpleNamespace(
        rungs=(
            SimpleNamespace(rung_id="rung-1", order=0, enabled=True),
            SimpleNamespace(rung_id="rung-2", order=1, enabled=True),
            SimpleNamespace(rung_id="rung-3", order=2, enabled=True),
        ),
        connections=(
            SimpleNamespace(source_component="source-1", source_output="Q", target_component="target-1", target_input="IN"),
        ),
    )
    dispatched = []
    monkeypatch.setattr(application, "read_control", lambda: model)
    monkeypatch.setattr(
        application,
        "execute",
        lambda command: dispatched.append(command) or SimpleNamespace(success=True),
    )
    workspace._toolbar.set_editing_enabled(True)
    buttons = {
        button.text(): button
        for button in workspace.findChildren(QPushButton)
    }

    buttons["Add Rung"].click()
    assert dispatched[-1].command_type == "control.add_rung"
    assert dispatched[-1].payload["order"] == 2

    workspace._interaction._selected_rung_id = "rung-2"
    buttons["Remove Rung"].click()
    assert dispatched[-1].command_type == "control.remove_rung"
    assert dispatched[-1].payload["rung_id"] == "rung-2"

    workspace._interaction._selected_component_id = "component-2"
    buttons["Remove Component"].click()
    assert dispatched[-1].command_type == "control.remove_component"
    assert dispatched[-1].payload["component_id"] == "component-2"

    buttons["Enable / Disable"].click()
    assert dispatched[-1].payload["rung_id"] == "rung-2"
    assert dispatched[-1].payload["enabled"] is False

    buttons["Move Up"].click()
    assert dispatched[-1].payload["rung_id"] == "rung-2"
    assert dispatched[-1].payload["order"] == 0

    buttons["Move Down"].click()
    assert dispatched[-1].command_type == "control.move_rung"
    assert dispatched[-1].payload["rung_id"] == "rung-2"
    assert dispatched[-1].payload["order"] == 2

    workspace._interaction._select_connection(("source-1", "Q", "target-1", "IN"))
    buttons["Remove Connection"].click()
    assert dispatched[-1].command_type == "control.disconnect_signals"
    assert dispatched[-1].payload == {
        "source_component": "source-1",
        "source_output": "Q",
        "target_component": "target-1",
        "target_input": "IN",
    }

    workspace.dispose()



def test_control_workspace_refreshes_canvas_and_status_from_application_events(qapp):
    application = create_application(Network())
    workspace = ControlWorkspace(
        application=application,
        selection_manager=SelectionManager(),
    )
    application.event_bus.subscribe(
        ApplicationEvent,
        workspace.update_coordinator.refresh,
    )

    component_result = application.execute(
        AddControlComponent(
            component_id="contact-refresh",
            component_type="normally_open_contact",
            rung_id="rung-refresh",
        )
    )
    assert component_result.success is True

    read_model = workspace.canvas.control_read_model
    assert read_model is not None
    assert any(rung.rung_id == "rung-refresh" for rung in read_model.rungs)
    assert any(component.component_id == "contact-refresh" for component in read_model.components)
    status_label = workspace.editor_status.findChild(QLabel)
    assert status_label is not None
    assert "1 rung(s)" in status_label.text()
    assert "1 component(s)" in status_label.text()

    workspace.dispose()




def test_connection_selection_projects_visible_graphical_highlight(qapp, monkeypatch):
    application = create_application(Network())
    workspace = ControlWorkspace(
        application=application,
        selection_manager=SelectionManager(),
    )
    identity = ("source-1", "Q", "target-1", "IN")
    item = SimpleNamespace(
        connection_identity=identity,
        selected=False,
        setSelected=lambda value: setattr(item, "selected", bool(value)),
    )
    monkeypatch.setattr(workspace.canvas, "items", lambda: (item,))
    monkeypatch.setattr(
        workspace.canvas,
        "clear_graphical_selection",
        lambda: setattr(item, "selected", False),
    )

    workspace._on_connection_selected(identity)
    assert item.selected is True

    workspace._on_connection_selected(None)
    assert item.selected is False

    workspace.dispose()


def test_remove_connection_rejects_stale_identity(qapp, monkeypatch):
    application = create_application(Network())
    workspace = ControlWorkspace(
        application=application,
        selection_manager=SelectionManager(),
    )
    model = SimpleNamespace(rungs=(), components=(), connections=())
    dispatched = []
    monkeypatch.setattr(application, "read_control", lambda: model)
    monkeypatch.setattr(application, "execute", lambda command: dispatched.append(command))
    workspace._interaction._select_connection(
        ("source-stale", "Q", "target-stale", "IN")
    )

    workspace._remove_selected_connection()

    assert dispatched == []
    assert workspace._interaction.selected_connection is None
    assert "no longer exists" in workspace.editor_status.findChild(QLabel).text()

    workspace.dispose()



def test_canvas_connection_selection_exposes_connection_to_remove_action(qapp, monkeypatch):
    application = create_application(Network())
    selection_manager = SelectionManager()
    workspace = ControlWorkspace(
        application=application,
        selection_manager=selection_manager,
    )
    identity = ("source-1", "Q", "target-1", "IN")
    connection_hit = {"identity": identity}
    monkeypatch.setattr(workspace.canvas, "component_at", lambda _x, _y: None)
    monkeypatch.setattr(
        workspace.canvas,
        "connection_at",
        lambda _x, _y: connection_hit["identity"],
    )
    monkeypatch.setattr(workspace.canvas, "rung_at", lambda _y: None)

    workspace._interaction._selected_component_id = "stale-component"
    workspace._interaction._selected_rung_id = "stale-rung"
    workspace._interaction.select_at(125.0, 80.0)

    assert workspace._interaction.selected_connection == identity
    assert selection_manager.get_selected_ids(domain=SelectionManager.CONNECTION) == (identity,)
    assert workspace._interaction.selected_component_id is None
    assert workspace._interaction.selected_rung_id is None
    assert workspace._inspector._selected_id is None
    assert "source-1.Q -> target-1.IN" in workspace.editor_status.findChild(QLabel).text()

    connection_hit["identity"] = None
    workspace._interaction.select_at(300.0, 140.0)
    assert workspace._interaction.selected_connection is None
    assert selection_manager.get_selected_ids(domain=SelectionManager.CONNECTION) == ()

    workspace.dispose()


def test_external_workbench_selection_clears_stale_control_inspector(qapp, monkeypatch):
    application = create_application(Network())
    selection_manager = SelectionManager()
    workspace = ControlWorkspace(
        application=application,
        selection_manager=selection_manager,
    )
    model = SimpleNamespace(
        rungs=(SimpleNamespace(rung_id="rung-local", order=0, enabled=True, component_ids=()),),
        components=(SimpleNamespace(component_id="control-local", rung_id="rung-local"),),
    )
    monkeypatch.setattr(application, "read_control", lambda: model)

    workspace._interaction._selected_rung_id = "rung-local"
    workspace._interaction._selected_component_id = "control-local"
    workspace._interaction._selected_connection = (
        "control-local", "Q", "control-other", "IN"
    )
    workspace._on_canonical_selection(("sld-bus-1",))

    assert workspace._interaction.selected_rung_id is None
    assert workspace._interaction.selected_component_id is None
    assert workspace._interaction._selected_connection is None
    assert workspace._inspector._selected_id is None

    workspace.dispose()

def test_component_move_refresh_preserves_canvas_selection_and_inspector(qapp, monkeypatch):
    application = create_application(Network())
    workspace = ControlWorkspace(
        application=application,
        selection_manager=SelectionManager(),
    )
    application.event_bus.subscribe(
        ApplicationEvent,
        workspace.update_coordinator.refresh,
    )
    first = application.execute(
        AddControlComponent(
            component_id="contact-move",
            component_type="normally_open_contact",
            rung_id="rung-move",
            position=0,
        )
    )
    second = application.execute(
        AddControlComponent(
            component_id="coil-move",
            component_type="coil",
            rung_id="rung-move",
            position=1,
        )
    )
    assert first.success and second.success

    workspace._interaction._select_component("contact-move")
    selected = workspace.canvas.find_item_by_object_id("contact-move")
    assert selected is not None and selected.isSelected()

    inspector_updates = []
    original_show_read_model = workspace._inspector.show_read_model

    def capture_inspector_read_model(model, component_id):
        component = next(
            (item for item in model.components if item.component_id == component_id),
            None,
        )
        inspector_updates.append(
            (component_id, None if component is None else component.position)
        )
        return original_show_read_model(model, component_id)

    monkeypatch.setattr(
        workspace._inspector,
        "show_read_model",
        capture_inspector_read_model,
    )
    moved = application.execute(
        MoveLadderElement(
            component_id="contact-move",
            rung_id="rung-move",
            position=1,
        )
    )

    assert moved.success
    projected = workspace.canvas.find_item_by_object_id("contact-move")
    assert projected is not None and projected.isSelected()
    assert workspace._interaction.selected_component_id == "contact-move"
    assert inspector_updates[-1] == ("contact-move", 1)

    workspace.dispose()

def test_move_component_previews_and_commits_to_empty_rung_position(qapp, monkeypatch):
    application = create_application(Network())
    workspace = ControlWorkspace(
        application=application,
        selection_manager=SelectionManager(),
    )
    application.event_bus.subscribe(
        ApplicationEvent,
        workspace.update_coordinator.refresh,
    )
    added = application.execute(
        AddControlComponent(
            component_id="move-preview-source",
            component_type="normally_open_contact",
            rung_id="move-preview-rung",
            position=0,
        )
    )
    assert added.success
    rung_added = application.execute(
        AddLadderRung(rung_id="move-preview-target-rung", order=1)
    )
    assert rung_added.success
    workspace.refresh()

    preview_types = []
    preview_positions = []
    monkeypatch.setattr(
        workspace.canvas,
        "create_semantic_preview",
        lambda component_type: preview_types.append(component_type),
    )
    monkeypatch.setattr(
        workspace.canvas,
        "update_semantic_preview",
        lambda *, order, position: preview_positions.append((order, position)),
    )

    workspace.activate_tool_id("component.move")
    source_x = LadderGeometryPolicy.component_x(0) + 45.0
    source_y = LadderGeometryPolicy.rung_y(0) + 23.0
    assert workspace._interaction.place(source_x, source_y) is None
    assert workspace._interaction._move_source == "move-preview-source"

    target_x = LadderGeometryPolicy.component_x(0) + 20.0
    target_y = LadderGeometryPolicy.rung_y(1) + 20.0
    workspace._interaction.preview(target_x, target_y)
    assert preview_types == ["normally_open_contact"]
    assert preview_positions == [(1, 0)]

    status_messages = []
    monkeypatch.setattr(workspace._interaction, "_on_status", status_messages.append)
    invalid_position_x = LadderGeometryPolicy.component_x(1) + 20.0
    workspace._interaction.preview(invalid_position_x, target_y)
    assert preview_types == ["normally_open_contact"]
    assert "valid insertion positions are 0 through 0" in status_messages[-1]
    assert workspace._interaction.place(invalid_position_x, target_y) is None
    assert workspace._interaction._move_source == "move-preview-source"

    # A target outside every rung must not consume the selected move source.
    assert workspace._interaction.place(target_x, 1000.0) is None
    assert workspace._interaction._move_source == "move-preview-source"

    moved = workspace._interaction.place(target_x, target_y)
    assert moved.success
    component = next(
        item for item in application.read_control().components
        if item.component_id == "move-preview-source"
    )
    assert component.rung_id == "move-preview-target-rung"
    assert component.position == 0
    assert workspace._interaction._move_source is None

    workspace.dispose()



def test_control_project_history_toolbar_uses_application_undo_redo(qapp, monkeypatch):
    application = create_application(Network())
    workspace = ControlWorkspace(application=application, selection_manager=SelectionManager())
    state = {"undo": True, "redo": False}
    calls = []
    monkeypatch.setattr(application, "can_undo_project", lambda: state["undo"])
    monkeypatch.setattr(application, "can_redo_project", lambda: state["redo"])

    def undo_project():
        calls.append("undo")
        state.update(undo=False, redo=True)
        return SimpleNamespace(success=True, message="Undid project command.")

    def redo_project():
        calls.append("redo")
        state.update(undo=True, redo=False)
        return SimpleNamespace(success=True, message="Redid project command.")

    monkeypatch.setattr(application, "undo_project", undo_project)
    monkeypatch.setattr(application, "redo_project", redo_project)
    workspace._toolbar.set_editing_enabled(True)
    workspace._toolbar.refresh_history_state()
    buttons = {button.text(): button for button in workspace.findChildren(QPushButton)}
    assert buttons["Undo"].isEnabled() is True
    assert buttons["Redo"].isEnabled() is False
    buttons["Undo"].click()
    assert calls == ["undo"]
    assert buttons["Undo"].isEnabled() is False
    assert buttons["Redo"].isEnabled() is True
    buttons["Redo"].click()
    assert calls == ["undo", "redo"]
    assert buttons["Undo"].isEnabled() is True
    assert buttons["Redo"].isEnabled() is False
    workspace.dispose()


def test_control_history_events_refresh_inspector_and_canonical_selection(qapp):
    from core.application.commands.control_commands import (
        ConnectControlSignals,
        DisconnectControlSignals,
        RemoveControlComponent,
        UpdateControlComponent,
    )

    application = create_application(Network())
    selection_manager = SelectionManager()
    workspace = ControlWorkspace(application=application, selection_manager=selection_manager)
    application.event_bus.subscribe(ApplicationEvent, workspace.update_coordinator.refresh)

    created = application.execute(AddControlComponent(
        component_id="timer-history", component_type="timer", rung_id="rung-history",
        configuration={"preset": 1.0, "mode": "ton"},
    ))
    assert created.success is True
    workspace._interaction._select_component("timer-history")
    assert selection_manager.selected_ids == ("timer-history",)

    updated = application.execute(UpdateControlComponent(
        component_id="timer-history", component_type="timer",
        configuration={"preset": 3.5, "mode": "ton"},
    ))
    assert updated.success is True
    assert "3.5" in workspace._inspector._configuration_label.text()

    undone = application.undo_project()
    assert undone is not None and undone.success is True
    restored = next(item for item in application.read_control().components if item.component_id == "timer-history")
    assert restored.configuration["preset"] == 1.0
    assert workspace._interaction.selected_component_id == "timer-history"
    assert selection_manager.selected_ids == ("timer-history",)
    projected = workspace.canvas.find_item_by_object_id("timer-history")
    assert projected is not None and projected.isSelected()
    assert "1.0" in workspace._inspector._configuration_label.text()

    redone = application.redo_project()
    assert redone is not None and redone.success is True
    assert "3.5" in workspace._inspector._configuration_label.text()

    removed = application.execute(RemoveControlComponent(component_id="timer-history"))
    assert removed.success is True
    assert workspace._interaction.selected_component_id is None
    assert selection_manager.selected_ids == ()
    assert workspace._inspector._selected_id is None

    # Connection selection is a canonical typed selection. Its Inspector view
    # refreshes on selection, and disconnect history clears stale identities.
    assert application.execute(AddControlComponent(
        component_id="contact-history",
        component_type="normally_open_contact",
        rung_id="rung-history",
    )).success is True
    assert application.execute(AddControlComponent(
        component_id="coil-history",
        component_type="coil",
        rung_id="rung-history",
    )).success is True
    identity = ("contact-history", "OUT", "coil-history", "IN")
    assert application.execute(ConnectControlSignals(
        source_component=identity[0],
        source_output=identity[1],
        target_component=identity[2],
        target_input=identity[3],
    )).success is True
    workspace._interaction._select_connection(identity)
    assert selection_manager.selected_ids == (identity,)
    assert str(identity) in workspace._inspector._configuration_label.text()

    disconnected = application.execute(DisconnectControlSignals(
        source_component=identity[0],
        source_output=identity[1],
        target_component=identity[2],
        target_input=identity[3],
    ))
    assert disconnected.success is True
    assert selection_manager.selected_ids == ()
    assert workspace._interaction._selected_connection is None

    assert application.undo_project().success is True
    restored_connections = {
        (item.source_component, item.source_output, item.target_component, item.target_input)
        for item in application.read_control().connections
    }
    assert identity in restored_connections
    assert selection_manager.selected_ids == ()
    workspace.dispose()
