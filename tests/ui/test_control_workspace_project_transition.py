from __future__ import annotations

from concurrent.futures import Future
from types import SimpleNamespace

from ui.control.control_workspace import ControlWorkspace


class _Timer:
    def __init__(self):
        self.started = 0
        self.stopped = 0

    def start(self):
        self.started += 1

    def stop(self):
        self.stopped += 1


class _Status:
    def __init__(self):
        self.messages = []

    def set_status(self, message):
        self.messages.append(message)


class _Report:
    def __init__(self):
        self.messages = []

    def setPlainText(self, message):
        self.messages.append(message)


def _manual_poll_workspace(future):
    application = SimpleNamespace(
        control_scheduler_state="stopped",
        control_scheduler_future_pending=False,
        collect_manual_control_cycle_future=lambda: future,
    )
    workspace = SimpleNamespace(
        _disposed=False,
        _manual_cycle_future=future,
        _manual_cycle_activation=None,
        _scheduler_timer=_Timer(),
        _application=application,
        _status=_Status(),
        _execution_report=_Report(),
        _activation_is_current=lambda _activation: False,
        _refresh_scheduler_controls=lambda _state: None,
        _present_cycle_result=lambda _result: (_ for _ in ()).throw(
            AssertionError("A stale result must not be presented.")
        ),
    )
    return workspace


def test_project_reset_retains_pending_manual_future_for_application_collection():
    future = Future()
    timer = _Timer()
    workspace = SimpleNamespace(
        _manual_cycle_future=future,
        _manual_cycle_activation=("project-old", 4),
        _scheduler_activation=("project-old", 4),
        _scheduler_session_pending=True,
        _scheduler_timer=timer,
        _application=SimpleNamespace(
            control_scheduler_future_pending=False,
            control_scheduler_state="stopped",
        ),
        _refresh_scheduler_controls=lambda _state: None,
    )

    ControlWorkspace._invalidate_project_execution(workspace)

    assert workspace._manual_cycle_future is future
    assert workspace._manual_cycle_activation is None
    assert workspace._scheduler_activation is None
    assert workspace._scheduler_session_pending is True
    assert timer.started == 1


def test_stale_manual_cycle_failure_is_collected_without_overwriting_new_project_ui():
    future = Future()
    future.set_exception(RuntimeError("outgoing project cycle failed"))
    workspace = _manual_poll_workspace(future)

    ControlWorkspace._poll_scheduler(workspace)

    assert workspace._manual_cycle_future is None
    assert workspace._status.messages == []
    assert workspace._execution_report.messages == []
    assert workspace._scheduler_timer.stopped == 1


def test_stale_manual_cycle_success_is_collected_without_presenting_old_result():
    future = Future()
    future.set_result(object())
    workspace = _manual_poll_workspace(future)

    ControlWorkspace._poll_scheduler(workspace)

    assert workspace._manual_cycle_future is None
    assert workspace._status.messages == []
    assert workspace._execution_report.messages == []
    assert workspace._scheduler_timer.stopped == 1


def test_stale_periodic_cycle_failure_is_collected_without_overwriting_new_project_ui():
    future = Future()
    future.set_exception(RuntimeError("outgoing project scheduler failed"))
    timer = _Timer()
    application = SimpleNamespace(
        control_scheduler_state="stopped",
        control_scheduler_future_pending=False,
        control_scheduler_error="Control execution stopped because the active project is transitioning.",
        collect_control_scheduler_future=lambda: future,
    )
    workspace = SimpleNamespace(
        _disposed=False,
        _manual_cycle_future=None,
        _scheduler_activation=None,
        _scheduler_session_pending=True,
        _scheduler_timer=timer,
        _application=application,
        _status=_Status(),
        _execution_report=_Report(),
        _activation_is_current=lambda _activation: False,
        _refresh_scheduler_controls=lambda _state: None,
        _present_cycle_result=lambda _result: (_ for _ in ()).throw(
            AssertionError("A stale result must not be presented.")
        ),
    )

    ControlWorkspace._poll_scheduler(workspace)

    assert workspace._scheduler_session_pending is False
    assert workspace._scheduler_activation is None
    assert workspace._status.messages == []
    assert workspace._execution_report.messages == []
    assert timer.stopped == 1


class _Control:
    def __init__(self):
        self.enabled = None

    def setEnabled(self, enabled):
        self.enabled = enabled


def test_paused_scheduler_remains_resumable_while_project_scope_is_current():
    workspace = SimpleNamespace(
        _manual_cycle_future=None,
        _manual_cycle_activation=None,
        _scheduler_activation=("project-current", 8),
        _scheduler_session_pending=True,
        _application=SimpleNamespace(control_scheduler_future_pending=False),
        _activation_is_current=lambda activation: activation == ("project-current", 8),
        _capture_project_activation=lambda: ("project-current", 8),
        _scheduler_start_button=_Control(),
        _scheduler_pause_button=_Control(),
        _scheduler_resume_button=_Control(),
        _scheduler_stop_button=_Control(),
        _cycle_time_input=_Control(),
        _cycle_period_input=_Control(),
    )

    ControlWorkspace._refresh_scheduler_controls(workspace, "paused")

    assert workspace._scheduler_start_button.enabled is False
    assert workspace._scheduler_pause_button.enabled is False
    assert workspace._scheduler_resume_button.enabled is True
    assert workspace._scheduler_stop_button.enabled is True
    assert workspace._cycle_time_input.enabled is False
    assert workspace._cycle_period_input.enabled is False


def test_execution_controls_are_disabled_without_an_active_project():
    workspace = SimpleNamespace(
        _manual_cycle_future=None,
        _manual_cycle_activation=None,
        _scheduler_activation=None,
        _scheduler_session_pending=False,
        _application=SimpleNamespace(control_scheduler_future_pending=False),
        _activation_is_current=lambda _activation: False,
        _capture_project_activation=lambda: None,
        _scheduler_start_button=_Control(),
        _scheduler_pause_button=_Control(),
        _scheduler_resume_button=_Control(),
        _scheduler_stop_button=_Control(),
        _cycle_time_input=_Control(),
        _cycle_period_input=_Control(),
    )

    ControlWorkspace._refresh_scheduler_controls(workspace, "stopped")

    assert workspace._scheduler_start_button.enabled is False
    assert workspace._scheduler_pause_button.enabled is False
    assert workspace._scheduler_resume_button.enabled is False
    assert workspace._scheduler_stop_button.enabled is False
    assert workspace._cycle_time_input.enabled is False
    assert workspace._cycle_period_input.enabled is False


def test_stopping_paused_scheduler_releases_session_for_restart():
    timer = _Timer()
    status = _Status()
    application = SimpleNamespace(
        control_scheduler_future_pending=False,
        stop_control_scheduler=lambda: {"state": "stopped"},
        collect_control_scheduler_future=lambda: None,
    )
    workspace = SimpleNamespace(
        _manual_cycle_future=None,
        _manual_cycle_activation=None,
        _scheduler_activation=("project-current", 8),
        _scheduler_session_pending=True,
        _scheduler_timer=timer,
        _application=application,
        _status=status,
        _activation_is_current=lambda activation: activation == ("project-current", 8),
        _refresh_scheduler_controls=lambda _state: None,
    )

    ControlWorkspace._stop_scheduler(workspace)

    assert workspace._scheduler_session_pending is False
    assert workspace._scheduler_activation is None
    assert timer.stopped == 1
    assert status.messages == ["Control scheduler stopped."]


def test_project_close_clears_pending_inspector_selection_and_edit_state(qapp):
    from core.application.bootstrap import create_application
    from core.application.events import ApplicationEvent
    from core.network.network import Network
    from ui.core.selection_manager import SelectionManager

    application = create_application(Network())
    application.new_project("Inspector project transition test")
    workspace = ControlWorkspace(
        application=application,
        selection_manager=SelectionManager(),
    )
    application.event_bus.subscribe(
        ApplicationEvent, workspace.update_coordinator.refresh
    )
    workspace._inspector._selected_id = "outgoing-component"
    workspace._inspector._selected_instance_id = "11111111-1111-4111-8111-111111111111"
    workspace._inspector._selected_type = "normally_open_contact"
    workspace._inspector._update_action_binding_button.setEnabled(True)

    application.close_project(decision="discard")

    assert workspace._inspector._selected_id is None
    assert workspace._inspector._selected_instance_id is None
    assert workspace._inspector._selected_type is None
    assert workspace._inspector._update_action_binding_button.isEnabled() is False
    assert workspace.canvas.control_read_model is None
    assert workspace._interaction.selected_component_id is None
    workspace.dispose()


def test_failed_transition_polls_to_retire_paused_scheduler_session():
    timer = _Timer()
    status = _Status()
    refreshed = []
    workspace = SimpleNamespace(
        _manual_cycle_future=None,
        _scheduler_session_pending=True,
        _application=SimpleNamespace(
            control_scheduler_state="stopped",
            control_scheduler_future_pending=False,
        ),
        _scheduler_timer=timer,
        _status=status,
        _refresh_scheduler_controls=lambda state: refreshed.append(state),
    )

    ControlWorkspace._refresh_execution_lifecycle(workspace)

    assert timer.started == 1
    assert timer.stopped == 0
    assert refreshed == ["stopped"]
    assert status.messages == []


def test_failed_transition_preserves_pending_future_for_existing_poller():
    timer = _Timer()
    future = Future()
    refreshed = []
    workspace = SimpleNamespace(
        _manual_cycle_future=future,
        _scheduler_session_pending=False,
        _application=SimpleNamespace(
            control_scheduler_state="stopped",
            control_scheduler_future_pending=False,
        ),
        _scheduler_timer=timer,
        _status=_Status(),
        _refresh_scheduler_controls=lambda state: refreshed.append(state),
    )

    ControlWorkspace._refresh_execution_lifecycle(workspace)

    assert workspace._manual_cycle_future is future
    assert timer.started == 1
    assert refreshed == ["stopped"]


def test_failed_transition_without_pending_execution_stops_timer_and_refreshes_status():
    timer = _Timer()
    status = _Status()
    refreshed = []
    workspace = SimpleNamespace(
        _manual_cycle_future=None,
        _scheduler_session_pending=False,
        _application=SimpleNamespace(
            control_scheduler_state="stopped",
            control_scheduler_future_pending=False,
        ),
        _scheduler_timer=timer,
        _status=status,
        _refresh_scheduler_controls=lambda state: refreshed.append(state),
    )

    ControlWorkspace._refresh_execution_lifecycle(workspace)

    assert timer.stopped == 1
    assert refreshed == ["stopped"]
    assert status.messages == [
        "Project transition failed; the previous project was restored. "
        "Control execution is stopped and can be restarted."
    ]
