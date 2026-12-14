from __future__ import annotations

from types import SimpleNamespace

import pytest

from ui.canvas.canvas_hit import CanvasHitKind, CanvasHitTarget
from ui.core.qt import QPointF
from ui.tools.wire_tool import WireTool


def test_preview_uses_the_computed_orthogonal_route_not_a_direct_chord():
    tool = object.__new__(WireTool)
    tool._start_position = (0.0, 0.0)
    tool._current_position = (20.0, 20.0)
    tool._route_points = ((0.0, 0.0), (0.0, 20.0), (20.0, 20.0))
    tool._route_valid = True

    assert tool._preview_polyline() == (
        (0.0, 0.0),
        (0.0, 20.0),
        (20.0, 20.0),
    )


def test_automatic_route_payload_preserves_only_engineer_visible_bends():
    points = ((0.0, 0.0), (0.0, 20.0), (30.0, 20.0), (30.0, 40.0))

    assert WireTool._route_payload_from_points(points) == {
        "routing_mode": "orthogonal",
        "ownership": "auto",
        "points": [[0.0, 20.0], [30.0, 20.0]],
    }


@pytest.mark.parametrize("terminal_kind", ["terminal_block", "terminal_point", "unsupported"])
def test_explicit_non_electrical_terminal_hit_never_falls_back_to_nearest_wire_snap(terminal_kind):
    calls = []

    class _SnapSystem:
        def snap(self, *args, **kwargs):
            calls.append(("nearest", args, kwargs))
            return SimpleNamespace(position=QPointF(10.0, 10.0))

    tool = object.__new__(WireTool)
    tool.event_position = lambda _event: QPointF(10.0, 10.0)
    tool.get_snap_system = lambda: _SnapSystem()
    if terminal_kind == "unsupported":
        hit = CanvasHitTarget(
            kind=CanvasHitKind.TERMINAL,
            terminal_kind=terminal_kind,
            equipment_id="TB-001",
        )
    else:
        hit = CanvasHitTarget.terminal(
            "terminal-1", terminal_kind, equipment_id="TB-001"
        )
    event = SimpleNamespace(
        presentation_hit=hit,
        endpoint_snap_tolerance_scene=8.0,
    )

    assert tool._snap(event) is None
    assert calls == []


def test_explicit_equipment_terminal_hit_uses_exact_identity_resolver():
    calls = []
    expected = SimpleNamespace(position=QPointF(12.0, 18.0))

    class _SnapSystem:
        def snap_equipment_terminal(self, position, **kwargs):
            calls.append(("exact", position, kwargs))
            return expected

        def snap(self, *args, **kwargs):
            calls.append(("nearest", args, kwargs))
            return SimpleNamespace(position=QPointF(99.0, 99.0))

    tool = object.__new__(WireTool)
    tool.event_position = lambda _event: QPointF(12.0, 18.0)
    tool.get_snap_system = lambda: _SnapSystem()
    hit = CanvasHitTarget.terminal(
        ("CB-001", "line"),
        "equipment_terminal",
        equipment_id="CB-001",
        terminal_role="line",
        terminal_id="CB-001:line",
    )
    event = SimpleNamespace(
        presentation_hit=hit,
        endpoint_snap_tolerance_scene=8.0,
    )

    assert tool._snap(event) is expected
    assert calls == [(
        "exact",
        QPointF(12.0, 18.0),
        {
            "equipment_id": "CB-001",
            "terminal_role": "line",
            "terminal_id": "CB-001:line",
            "object_tolerance": 8.0,
        },
    )]
