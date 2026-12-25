from __future__ import annotations

from uuid import uuid4

import pytest

from core.application.application import Application
from core.application.command import Command
from core.application.command_manager import CommandManager
from core.application.project_lifecycle import ProjectLifecycleService


def test_application_shutdown_is_idempotent_and_rejects_new_commands() -> None:
    application = Application(CommandManager(context=object()))

    application.shutdown(wait=False)
    application.shutdown(wait=False)

    with pytest.raises(RuntimeError, match="shut down"):
        application.execute(
            Command(command_type="test.noop", payload={}, command_id=uuid4())
        )


def test_application_detaches_only_its_lifecycle_callbacks() -> None:
    events: list[str] = []
    other_owner = object()
    lifecycle = ProjectLifecycleService(
        network=object(),
        network_factory=object,
        activate_network=lambda _network: None,
    )

    def other_activator(*_args):
        events.append("other-owner")
        return None

    lifecycle.compose_project_state_activator(other_activator, owner=other_owner)
    application = Application(CommandManager(context=object()))
    application.attach_project_lifecycle(lifecycle)

    assert lifecycle._project_state_activator is not None
    application.shutdown(wait=False)

    assert lifecycle._project_state_activator is not None
    lifecycle._project_state_activator(None, None, object(), 1)
    assert events == ["other-owner"]
