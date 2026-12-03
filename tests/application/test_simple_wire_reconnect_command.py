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


def test_reconnect_service_keeps_connection_id_and_transaction_rollback_restores_original():
    from types import SimpleNamespace

    from core.application.services.simple_wire_service import SimpleWireConnectionService
    from core.application.transaction import Transaction
    from core.network import SimpleWireConnection

    class FakeNetwork:
        def __init__(self):
            token = object()
            self._junctions = SimpleNamespace(_network_token=token)
            self._token = token
            self.connections = {}

        def get_junction(self, junction_id):
            return SimpleNamespace(_gridforge_network_token=self._token, junction_id=junction_id)

        def get_simple_wire_connection(self, connection_id):
            return self.connections[connection_id]

        def add_simple_wire_connection(self, connection):
            if connection.connection_id in self.connections:
                raise ValueError("duplicate connection")
            self.connections[connection.connection_id] = connection

        def remove_simple_wire_connection(self, connection_id):
            return self.connections.pop(connection_id)

    network = FakeNetwork()
    source = _endpoint("source")
    target = _endpoint("target")
    replacement = _endpoint("replacement")
    original = SimpleWireConnection("SWC-55", source, target)
    network.add_simple_wire_connection(original)
    command = ReconnectSimpleWireConnectionCommand(
        connection_id="SWC-55",
        source_endpoint=source,
        target_endpoint=target,
        end="target",
        replacement_endpoint=replacement,
    )
    transaction = Transaction()
    result = SimpleWireConnectionService().execute(
        command, SimpleNamespace(network=network), transaction
    )

    assert result.success
    assert network.get_simple_wire_connection("SWC-55").endpoint_a == source
    assert network.get_simple_wire_connection("SWC-55").endpoint_b == replacement
    assert result.metadata["reconnected_end"] == "target"

    transaction.rollback()
    restored = network.get_simple_wire_connection("SWC-55")
    assert restored.endpoint_a == source
    assert restored.endpoint_b == target
