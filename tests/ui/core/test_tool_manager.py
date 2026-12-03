# ============================================================
# File: tests/ui/core/test_tool_manager.py
# GridForge V2 — ToolManager Tests
# Author: Subhendu Mishra
# ============================================================

from __future__ import annotations

import pytest

from ui.core.tool_manager import ToolManager


class Tool:
    def __init__(self, **dependencies):
        self.dependencies = dependencies
        self.active = False
        self.disposed = False

    def activate(self):
        self.active = True

    def deactivate(self):
        self.active = False

    def cancel(self):
        return True

    def reset(self):
        pass

    def dispose(self):
        self.disposed = True


@pytest.fixture
def dependencies():
    return {
        "controller": object(),
        "application": object(),
        "selection_manager": object(),
        "snap_system": object(),
    }


def test_requires_canonical_application_dependencies(dependencies):
    manager = ToolManager(**dependencies)
    assert manager.application is dependencies["application"]
    assert manager.selection_manager is dependencies["selection_manager"]
    assert manager.snap_system is dependencies["snap_system"]


def test_rejects_missing_application(dependencies):
    dependencies.pop("application")
    with pytest.raises(TypeError):
        ToolManager(**dependencies)


def test_rejects_obsolete_command_manager_keyword(dependencies):
    dependencies["command_manager"] = object()
    with pytest.raises(TypeError):
        ToolManager(**dependencies)


def test_registered_tool_receives_one_canonical_dependency_contract(dependencies):
    manager = ToolManager(**dependencies)
    created = []

    def factory(**kwargs):
        created.append(kwargs)
        return Tool(**kwargs)

    manager.register_tool("test", factory)
    manager.activate("test")

    assert len(created) == 1
    assert created[0]["controller"] is dependencies["controller"]
    assert created[0]["application"] is dependencies["application"]
    assert created[0]["selection_manager"] is dependencies["selection_manager"]
    assert created[0]["snap_system"] is dependencies["snap_system"]
    assert manager.get_current_tool().active is True


class ActiveCreationContext:
    active = True

    def snapshot_draft(self):
        return None

    def restore_draft(self, draft):
        return None

    def cancel(self):
        self.active = False


def test_lifecycle_aware_switch_cancels_only_transient_creation(dependencies):
    context = ActiveCreationContext()
    manager = ToolManager(**dependencies, creation_context=context)
    first = Tool()
    second = Tool()
    manager.register_tool("first", lambda **_: first)
    manager.register_tool("second", lambda **_: second)
    manager.activate("first")

    manager.activate("second", cancel_active_creation=True)

    assert context.active is False
    assert first.active is False
    assert second.active is True
    assert manager.get_current_tool_id() == "second"


def test_strict_switch_still_rejects_active_creation(dependencies):
    context = ActiveCreationContext()
    manager = ToolManager(**dependencies, creation_context=context)
    first = Tool()
    second = Tool()
    manager.register_tool("first", lambda **_: first)
    manager.register_tool("second", lambda **_: second)
    manager.activate("first")

    with pytest.raises(RuntimeError, match="explicitly cancelled"):
        manager.activate("second")

    assert context.active is True
    assert first.active is True
    assert manager.get_current_tool_id() == "first"


def test_failed_activation_restores_previous_tool(dependencies):
    manager = ToolManager(**dependencies)
    first = Tool()

    class FailingTool(Tool):
        def activate(self):
            raise RuntimeError("activation failure")

    manager.register_tool("first", lambda **_: first)
    manager.register_tool("second", lambda **_: FailingTool())
    manager.activate("first")

    with pytest.raises(RuntimeError, match="activation failure"):
        manager.activate("second")

    assert manager.get_current_tool() is first
    assert manager.get_current_tool_id() == "first"
    assert first.active is True


def test_manager_owns_tool_lifecycle(dependencies):
    manager = ToolManager(**dependencies)
    tool = Tool()
    manager.register_tool("test", lambda **_: tool)
    manager.activate("test")
    manager.dispose()

    assert tool.disposed is True


def test_line_and_cable_explicit_wire_gesture_uses_branch_replacement_tool(dependencies):
    class Interaction(Tool):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.started = None
            self.pressed = None

        def begin(self, equipment_type, **kwargs):
            self.started = (equipment_type, kwargs)

        def mouse_press(self, event):
            self.pressed = event
            return True

    branch_tool = Interaction()
    insertion_tool = Interaction()
    manager = ToolManager(**dependencies)
    manager.register_tool("branch-replacement", lambda **_: branch_tool)
    manager.register_tool("electrical-insertion", lambda **_: insertion_tool)

    assert manager.begin_equipment_insertion(
        "line",
        creation_parameters={"resistance_ohm": 0.1},
        orientation=90.0,
        initial_event={"position": (10.0, 5.0)},
    )
    assert branch_tool.started[0] == "line"
    assert branch_tool.started[1]["orientation"] == 90.0
    assert branch_tool.pressed == {"position": (10.0, 5.0)}
    assert insertion_tool.started is None
    manager.cancel()

    assert manager.begin_equipment_insertion(
        "cable",
        creation_parameters={"length_km": 0.2},
    )
    assert branch_tool.started[0] == "cable"
    manager.cancel()


def test_breaker_insertion_keeps_series_insertion_tool(dependencies):
    class Interaction(Tool):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.started = None

        def begin(self, equipment_type, **kwargs):
            self.started = equipment_type

    branch_tool = Interaction()
    insertion_tool = Interaction()
    manager = ToolManager(**dependencies)
    manager.register_tool("branch-replacement", lambda **_: branch_tool)
    manager.register_tool("electrical-insertion", lambda **_: insertion_tool)

    assert manager.begin_equipment_insertion(
        "breaker",
        creation_parameters={},
    )
    assert insertion_tool.started == "breaker"
    assert branch_tool.started is None
