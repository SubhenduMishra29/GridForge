from __future__ import annotations

import pytest

from core.application.commands.simple_wire_commands import (
    ReconnectSimpleWireConnectionCommand,
    RECONNECT_SIMPLE_WIRE,
)
from core.network import TopologyEndpointReference


def _endpoint(name: str) -> TopologyEndpointReference:
    return TopologyEndpointReference.from_junction(name)


@pytest.mark.parametrize("end", ("source", "target"))
def test_reconnect_command_preserves_wire_identity_and_inverse_restores_selected_end(end):
    source = _endpoint("junction-source")
    target = _endpoint("junction-target")
    replacement = _endpoint("junction-replacement")
    command = ReconnectSimpleWireConnectionCommand(
        connection_id="SWC-42",
        source_endpoint=source,
        target_endpoint=target,
        end=end,
        replacement_endpoint=replacement,
        presentation_layer_id="protection",
    )

    assert command.command_type == RECONNECT_SIMPLE_WIRE
    assert command.connection_id == "SWC-42"
    inverse = command.inverse()
    assert inverse.connection_id == "SWC-42"
    assert inverse.payload["end"] == end
    assert inverse.payload["source_endpoint"] == (
        replacement if end == "source" else source
    )
    assert inverse.payload["target_endpoint"] == (
        replacement if end == "target" else target
    )
    assert inverse.payload["replacement_endpoint"] == (
        source if end == "source" else target
    )
    assert inverse.payload["presentation_layer_id"] == "protection"


def test_reconnect_command_rejects_ambiguous_end_and_self_replacement():
    source = _endpoint("junction-source")
    target = _endpoint("junction-target")

    with pytest.raises(ValueError, match="end must"):
        ReconnectSimpleWireConnectionCommand(
            connection_id="SWC-43",
            source_endpoint=source,
            target_endpoint=target,
            end="middle",
            replacement_endpoint=_endpoint("junction-new"),
        )

    with pytest.raises(ValueError, match="Replacement endpoint"):
        ReconnectSimpleWireConnectionCommand(
            connection_id="SWC-44",
            source_endpoint=source,
            target_endpoint=target,
            end="source",
            replacement_endpoint=source,
        )
