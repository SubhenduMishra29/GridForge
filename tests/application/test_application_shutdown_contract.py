from __future__ import annotations

from uuid import uuid4

import pytest

from core.application.application import Application
from core.application.command import Command
from core.application.command_manager import CommandManager


def test_application_shutdown_is_idempotent_and_rejects_new_commands() -> None:
    application = Application(CommandManager(context=object()))

    application.shutdown(wait=False)
    application.shutdown(wait=False)

    with pytest.raises(RuntimeError, match="shut down"):
        application.execute(
            Command(command_type="test.noop", payload={}, command_id=uuid4())
        )
