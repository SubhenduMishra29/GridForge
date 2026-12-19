from __future__ import annotations

from core.application.bootstrap import create_application
from core.application.commands.control_commands import AddControlComponent
from core.network.network import Network
from ui.canvas.control_canvas import ControlCanvas
from ui.events.control_update_coordinator import ControlUpdateCoordinator
from core.application.events import ApplicationEvent, ProjectClosed, ProjectTransitionFailed


def test_application_control_event_reaches_control_canvas_refresh_path():
    application = create_application(Network())
    canvas = ControlCanvas()
    refresh_calls = []

    coordinator = ControlUpdateCoordinator(
        application=application,
        canvas=canvas,
        canvas_refresh=lambda: refresh_calls.append(True),
    )
    application.event_bus.subscribe(ApplicationEvent, coordinator.refresh)

    result = application.execute(
        AddControlComponent(
            component_id="contact-1",
            component_type="normally_open_contact",
            rung_id="rung-1",
        )
    )

    assert result.success is True
    assert refresh_calls == [True]
    assert canvas.control_read_model is not None
    assert any(component.component_id == "contact-1" for component in canvas.control_read_model.components)

    coordinator.dispose()


def test_project_closed_resets_control_projection_after_lifecycle_generation_advances():
    application = create_application(Network())
    application.new_project("Control lifecycle test")
    canvas = ControlCanvas()
    project_resets = []
    runtime_resets = []
    refresh_calls = []
    coordinator = ControlUpdateCoordinator(
        application=application,
        canvas=canvas,
        canvas_refresh=lambda: refresh_calls.append(True),
        project_reset=lambda: project_resets.append(True),
        runtime_reset=lambda: runtime_resets.append(True),
    )
    application.event_bus.subscribe(ApplicationEvent, coordinator.refresh)
    coordinator.refresh_current()
    generation_before_close = application.project_lifecycle.activation_generation

    application.close_project(decision="discard")

    assert application.project_lifecycle.context is None
    assert application.project_lifecycle.activation_generation == generation_before_close + 1
    assert project_resets == [True]
    assert runtime_resets == [True]
    assert canvas.control_read_model is None
    assert refresh_calls[-1] is True
    coordinator.dispose()


def test_delayed_project_closed_does_not_reset_replacement_control_project():
    application = create_application(Network())
    old_context = application.new_project("Outgoing project")
    old_generation = application.project_lifecycle.activation_generation
    application.new_project("Replacement project", decision="discard")
    canvas = ControlCanvas()
    project_resets = []
    coordinator = ControlUpdateCoordinator(
        application=application,
        canvas=canvas,
        canvas_refresh=lambda: None,
        project_reset=lambda: project_resets.append(True),
    )
    coordinator.refresh_current()
    active_model = canvas.control_read_model

    coordinator.refresh(ProjectClosed(metadata={
        "project_id": old_context.project_id,
        "activation_generation": old_generation,
        "operation": "close",
    }))

    assert project_resets == []
    assert canvas.control_read_model is active_model
    coordinator.dispose()


def test_control_canvas_reset_scene_clears_read_model_and_transient_items(qapp):
    application = create_application(Network())
    application.new_project("Control canvas reset test")
    canvas = ControlCanvas()
    canvas.project(application.read_control())
    canvas.create_semantic_preview("coil")

    assert canvas.control_read_model is not None
    assert canvas.get_item_count() > 0

    canvas.reset_scene()

    assert canvas.control_read_model is None
    assert canvas.get_item_count() == 0
    assert canvas._preview_item is None
    assert canvas._connection_preview is None
    assert canvas._rung_preview_item is None


def test_rollback_complete_transition_failure_refreshes_execution_state_only():
    application = create_application(Network())
    application.new_project("Rollback-complete Control test")
    context = application.project_lifecycle.context
    generation = application.project_lifecycle.activation_generation
    canvas = ControlCanvas()
    history_refreshes = []
    state_refreshes = []
    execution_refreshes = []
    project_resets = []
    runtime_resets = []
    coordinator = ControlUpdateCoordinator(
        application=application,
        canvas=canvas,
        canvas_refresh=lambda: None,
        history_refresh=lambda: history_refreshes.append(True),
        state_refresh=lambda: state_refreshes.append(True),
        project_reset=lambda: project_resets.append(True),
        runtime_reset=lambda: runtime_resets.append(True),
        execution_state_refresh=lambda: execution_refreshes.append(True),
    )
    coordinator.refresh_current()
    active_model = canvas.control_read_model

    coordinator.refresh(ProjectTransitionFailed(metadata={
        "project_id": context.project_id,
        "activation_generation": generation,
        "rollback_complete": True,
        "lifecycle_state": "ACTIVE",
        "failure_type": "RuntimeError",
    }))

    assert history_refreshes == [True]
    assert state_refreshes == [True]
    assert execution_refreshes == [True]
    assert project_resets == []
    assert runtime_resets == []
    assert canvas.control_read_model is active_model
    coordinator.dispose()
    application.shutdown()


def test_incomplete_transition_rollback_clears_control_projection():
    application = create_application(Network())
    application.new_project("Rollback-incomplete Control test")
    context = application.project_lifecycle.context
    generation = application.project_lifecycle.activation_generation
    canvas = ControlCanvas()
    project_resets = []
    runtime_resets = []
    coordinator = ControlUpdateCoordinator(
        application=application,
        canvas=canvas,
        canvas_refresh=lambda: None,
        project_reset=lambda: project_resets.append(True),
        runtime_reset=lambda: runtime_resets.append(True),
    )
    coordinator.refresh_current()
    assert canvas.control_read_model is not None
    application.project_lifecycle._state = "ROLLBACK_FAILED"

    coordinator.refresh(ProjectTransitionFailed(metadata={
        "project_id": context.project_id,
        "activation_generation": generation,
        "rollback_complete": False,
        "lifecycle_state": "ROLLBACK_FAILED",
        "failure_type": "RuntimeError",
    }))

    assert project_resets == [True]
    assert runtime_resets == [True]
    assert canvas.control_read_model is None
    coordinator.dispose()
    application.shutdown()
