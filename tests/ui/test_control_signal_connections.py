"""Source regressions for typed Control port connection preflight."""

import pytest

from ui.control.ladder.ladder_interaction import LadderInteraction
from ui.items.control_items import ControlPortDirection, ControlPortPresentation


def _port(component, name, direction, signal_type):
    return ControlPortPresentation(
        component_id=component,
        port_name=name,
        direction=direction,
        signal_type=signal_type,
        scene_position=(0.0, 0.0),
    )


@pytest.mark.parametrize(
    ("source_type", "target_type", "expected"),
    [
        ("bool", "bool", True),
        ("int", "float", True),
        ("float", "int", True),
        ("bool", "int", False),
        ("int", "bool", False),
        ("unknown", "unknown", False),
        ("str", "str", False),
    ],
)
def test_connection_preflight_accepts_only_supported_typed_pairs(
    source_type, target_type, expected
):
    source = _port("source", "OUT", ControlPortDirection.OUTPUT, source_type)
    target = _port("target", "IN", ControlPortDirection.INPUT, target_type)

    valid, _reason = LadderInteraction._validate_connection(
        None, source, target
    )

    assert valid is expected


def test_connection_preflight_rejects_wrong_port_directions():
    source = _port("source", "IN", ControlPortDirection.INPUT, "bool")
    target = _port("target", "OUT", ControlPortDirection.OUTPUT, "bool")

    valid, reason = LadderInteraction._validate_connection(
        None, source, target
    )

    assert valid is False
    assert "OUTPUT" in reason


def test_connection_preflight_rejects_same_component():
    source = _port("same", "OUT", ControlPortDirection.OUTPUT, "bool")
    target = _port("same", "IN", ControlPortDirection.INPUT, "bool")

    valid, reason = LadderInteraction._validate_connection(
        None, source, target
    )

    assert valid is False
    assert "self-connections" in reason
