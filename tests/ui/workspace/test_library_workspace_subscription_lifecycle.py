from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.application.events import (
    ElementCreated,
    ElementRemoved,
    ElementUpdated,
    NetworkChanged,
    NetworkCommitted,
    ProjectClosed,
    ProjectLoaded,
)
from ui.editors.library.library_workspace_view import LibraryWorkspaceView


class _EventBus:
    def __init__(self) -> None:
        self.subscriptions: list[tuple[type, object]] = []
        self.fail_subscribe_type: type | None = None
        self.fail_unsubscribe_type: type | None = None
        self.unsubscribe_failures_remaining = 0

    def subscribe(self, event_type: type, callback: object) -> None:
        if event_type is self.fail_subscribe_type:
            raise RuntimeError(f"subscribe failed: {event_type.__name__}")
        self.subscriptions.append((event_type, callback))

    def unsubscribe(self, event_type: type, callback: object) -> None:
        if (
            event_type is self.fail_unsubscribe_type
            and self.unsubscribe_failures_remaining
        ):
            self.unsubscribe_failures_remaining -= 1
            raise RuntimeError(f"unsubscribe failed: {event_type.__name__}")
        try:
            self.subscriptions.remove((event_type, callback))
        except ValueError:
            raise RuntimeError("subscription is not registered") from None


class _Registry:
    def catalogue(self) -> tuple[object, ...]:
        return ()


class _ToolManager:
    def activate(self, tool_id: str, *, cancel_active_creation: bool = False):
        return SimpleNamespace(tool_id=tool_id)


class _Application:
    def __init__(self, event_bus: _EventBus) -> None:
        self.event_bus = event_bus

    def read_network(self):
        return SimpleNamespace(elements=())


def _make_view(qapp, event_bus: _EventBus) -> LibraryWorkspaceView:
    return LibraryWorkspaceView(
        application=_Application(event_bus),
        equipment_registry=_Registry(),
        tool_manager=_ToolManager(),
    )


def test_partial_library_event_subscription_is_rolled_back(qapp) -> None:
    event_bus = _EventBus()
    event_bus.fail_subscribe_type = ElementCreated

    with pytest.raises(RuntimeError, match="subscribe failed"):
        _make_view(qapp, event_bus)

    assert event_bus.subscriptions == []


def test_library_event_unsubscribe_failure_is_retained_for_retry(qapp) -> None:
    event_bus = _EventBus()
    view = _make_view(qapp, event_bus)
    event_bus.fail_unsubscribe_type = ProjectClosed
    event_bus.unsubscribe_failures_remaining = 1

    with pytest.raises(BaseExceptionGroup, match="cleanup remains retryable"):
        view.dispose()

    assert event_bus.subscriptions == [(ProjectClosed, view._event_callback)]
    assert view._subscriptions == [(ProjectClosed, view._event_callback)]
    assert view._accept_events is False
    assert view._disposed is False

    view.dispose()

    assert event_bus.subscriptions == []
    assert view._subscriptions == []
    assert view._disposed is True
