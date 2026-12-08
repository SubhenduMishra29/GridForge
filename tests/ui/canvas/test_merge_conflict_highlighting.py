from __future__ import annotations

from ui.canvas.sld_canvas_render_system import SLDCanvasRenderSystem
import pytest
from ui.styling.presentation_style import VisualState, visual_brush
from ui.styling.style_tokens import DEFAULT_STYLE_TOKENS


class _Item:
    def __init__(self):
        self.states = []

    def isVisible(self):
        return True

    def set_visual_state(self, state):
        self.states.append(state)


def test_render_system_highlights_only_realized_merge_conflict_entities():
    system = object.__new__(SLDCanvasRenderSystem)
    node = _Item()
    connection = _Item()
    system._items = {"BUS-1": (node,), "WIRE-1": (connection,)}
    system._highlighted_merge_conflict_ids = set()

    matched = system.highlight_merge_conflicts(("BUS-1", "WIRE-1", "MISSING"))

    assert matched == ("BUS-1", "WIRE-1")
    with pytest.raises(TypeError, match="not a string"):
        system.highlight_merge_conflicts("BUS-1")
    with pytest.raises(ValueError, match="non-empty strings"):
        system.highlight_merge_conflicts(("BUS-1", ""))
    assert node.states == [VisualState.CONFLICT]
    assert connection.states == [VisualState.CONFLICT]
    system.clear_merge_conflict_highlight()
    assert node.states[-1] is VisualState.NORMAL
    assert connection.states[-1] is VisualState.NORMAL


def test_conflict_visual_state_uses_dedicated_deep_orange_token(qapp):
    assert DEFAULT_STYLE_TOKENS.state_conflict == "#E65100"
    brush = visual_brush("symbol", VisualState.CONFLICT)
    assert brush.color().name().upper() == "#E65100"
