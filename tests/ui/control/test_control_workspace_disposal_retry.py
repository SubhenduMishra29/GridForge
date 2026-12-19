from __future__ import annotations

from types import SimpleNamespace

from ui.control.control_workspace import ControlWorkspace


class _Signal:
    def disconnect(self, _callback: object) -> None:
        return None


def test_control_workspace_retries_only_failed_teardown_step() -> None:
    calls: dict[str, int] = {}

    def operation(name: str, *, fail_first: bool = False):
        def run() -> None:
            calls[name] = calls.get(name, 0) + 1
            if fail_first and calls[name] == 1:
                raise RuntimeError(f"{name} cleanup failed")
        return run

    workspace = SimpleNamespace(
        _disposed=False,
        _dispose_pending_steps=None,
        _scheduler_timer=SimpleNamespace(stop=operation("timer")),
        _stop_scheduler_for_disposal=operation("scheduler"),
        bind_instrumentation_navigator=lambda navigator: operation("navigator")(),
        _selection_manager=SimpleNamespace(selection_state_changed=_Signal()),
        _on_canonical_selection=lambda _ids: None,
        _disconnect_owned_signal=ControlWorkspace._disconnect_owned_signal,
        _interaction=SimpleNamespace(clear_project_state=operation("interaction")),
        _view=SimpleNamespace(dispose=operation("view", fail_first=True)),
        _coordinator=SimpleNamespace(dispose=operation("coordinator")),
    )

    try:
        ControlWorkspace.dispose(workspace)
    except BaseExceptionGroup as exc:
        assert "failed cleanup steps remain retryable" in str(exc)
    else:
        raise AssertionError("Expected first Control view teardown to fail")

    assert workspace._disposed is True
    assert [label for label, _operation in workspace._dispose_pending_steps] == [
        "Control view"
    ]
    first_pass = dict(calls)

    ControlWorkspace.dispose(workspace)

    assert workspace._dispose_pending_steps == []
    assert calls["view"] == 2
    assert all(value == 1 for name, value in calls.items() if name != "view")
    assert first_pass == {name: value for name, value in calls.items() if name != "view"}
