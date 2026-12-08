from __future__ import annotations

from ui.tools.select_tool import SelectTool


def _tool_with_selected_draft_wire():
    tool = SelectTool.__new__(SelectTool)
    tool._selected_draft_wire_hit = object()
    tool._reconnect_armed = False
    tool._reconnect_end = None
    tool._ensure_active = lambda: None
    tool._event_key = lambda event: event
    tool._event_modifiers = lambda event: 0
    tool._report_reconnect_status = lambda message: None
    tool._commit_group_transform = lambda **kwargs: (_ for _ in ()).throw(
        AssertionError("reconnect shortcut must not invoke group transforms")
    )
    return tool


def test_reconnect_shortcut_requires_selected_draft_wire():
    tool = _tool_with_selected_draft_wire()
    tool._selected_draft_wire_hit = None

    assert tool.on_key_press("R") is False
    assert tool._reconnect_armed is False
    assert tool._reconnect_end is None


def test_reconnect_requires_explicit_source_or_target_choice():
    tool = _tool_with_selected_draft_wire()

    assert tool.on_key_press("R") is True
    assert tool._reconnect_armed is True
    assert tool._reconnect_end is None

    assert tool.on_key_press("S") is True
    assert tool._reconnect_end == "source"

    assert tool.on_key_press("T") is True
    assert tool._reconnect_end == "target"


def test_reconnect_source_shortcut_is_not_consumed_as_group_scale():
    tool = _tool_with_selected_draft_wire()

    assert tool.on_key_press("R") is True
    assert tool.on_key_press("S") is True
    assert tool._reconnect_end == "source"


def test_escape_cancels_reconnect_and_clears_preview():
    tool = _tool_with_selected_draft_wire()
    cleared = []
    tool._clear_draft_wire_reconnect_preview = lambda: cleared.append(True)
    tool._cancel_transient_insertion = lambda: None
    tool._clear_pointer_state = lambda: None
    tool._grab_mode = False
    tool._grab_axis = None
    tool._pivot_pick_pending = False
    tool._rotation_pivot = None
    tool._pressed_scene_position = None
    tool._dragging = False
    tool._insertion_active = False
    tool._route_edit_bend_index = None

    tool.on_key_press("R")
    tool.on_key_press("T")
    assert tool.on_cancel() is True
    assert tool._reconnect_armed is False
    assert tool._reconnect_end is None
    assert cleared == [True]



def test_reconnect_selection_is_bound_to_the_document_where_wire_was_selected():
    tool = _tool_with_selected_draft_wire()
    messages = []
    tool.application = type("Application", (), {
        "presentation": type("Presentation", (), {"document_id": "doc-B"})()
    })()
    tool.controller = type("Controller", (), {
        "show_status_message": messages.append
    })()
    tool._selected_draft_wire_document_id = "doc-A"
    tool._clear_draft_wire_reconnect_preview = lambda: None

    assert tool._reconnect_selection_is_current() is False
    assert tool._selected_draft_wire_hit is None
    assert tool._selected_draft_wire_document_id is None
    assert tool._reconnect_armed is False
    assert tool._reconnect_end is None
    assert messages and "active SLD document changed" in messages[-1]


def test_reconnect_selection_accepts_only_its_original_active_document():
    tool = _tool_with_selected_draft_wire()
    tool.application = type("Application", (), {
        "presentation": type("Presentation", (), {"document_id": "doc-A"})()
    })()
    tool._selected_draft_wire_document_id = "doc-A"

    assert tool._reconnect_selection_is_current() is True
