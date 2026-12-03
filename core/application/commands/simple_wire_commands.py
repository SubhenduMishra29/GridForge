# ============================================================
# File: core/application/commands/simple_wire_commands.py
# GridForge V2 — Simple Wire Application Commands
# ============================================================

"""Immutable commands for authoritative Simple Wire relationships."""

from __future__ import annotations

from uuid import UUID, uuid4

from core.model import EndpointReference
from core.network import TopologyEndpointReference
from ..command import Command
from ..reversible import ReversibleCommand


CREATE_SIMPLE_WIRE = "connectivity.create_simple_wire"
REMOVE_SIMPLE_WIRE = "connectivity.remove_simple_wire"
RECONNECT_SIMPLE_WIRE = "connectivity.reconnect_simple_wire"


class CreateSimpleWireConnectionCommand(ReversibleCommand):
    """Create one immutable Simple Wire relationship."""

    def __init__(
        self,
        *,
        endpoint_a: EndpointReference | TopologyEndpointReference,
        endpoint_b: EndpointReference | TopologyEndpointReference,
        connection_id: str | None = None,
        presentation_route: dict | None = None,
        presentation_layer_id: str = "default",
        command_id: UUID | None = None,
        correlation_id: UUID | None = None,
        causation_id: UUID | None = None,
    ) -> None:
        endpoint_a = _topology_endpoint(endpoint_a)
        endpoint_b = _topology_endpoint(endpoint_b)
        if not isinstance(presentation_layer_id, str) or not presentation_layer_id.strip():
            raise ValueError("presentation_layer_id must be a non-empty string.")
        resolved_connection_id = connection_id or f"SWC-{uuid4().hex}"
        super().__init__(
            command_type=CREATE_SIMPLE_WIRE,
            payload={
                "connection_id": resolved_connection_id,
                "endpoint_a": endpoint_a,
                "endpoint_b": endpoint_b,
                "presentation_route": None if presentation_route is None else dict(presentation_route),
                "presentation_layer_id": presentation_layer_id.strip(),
            },
            command_id=command_id or uuid4(),
            correlation_id=correlation_id,
            causation_id=causation_id,
        )

    @property
    def connection_id(self) -> str:
        return str(self.payload["connection_id"])

    def inverse(self) -> Command:
        return RemoveSimpleWireConnectionCommand(
            connection_id=self.connection_id,
            endpoint_a=self.payload["endpoint_a"],
            endpoint_b=self.payload["endpoint_b"],
            presentation_route=self.payload.get("presentation_route"),
            presentation_layer_id=self.payload.get("presentation_layer_id", "default"),
            correlation_id=self.correlation_id,
            causation_id=self.command_id,
        )


class RemoveSimpleWireConnectionCommand(ReversibleCommand):
    """Remove one Simple Wire relationship while preserving its identity."""

    def __init__(
        self,
        *,
        connection_id: str,
        endpoint_a: EndpointReference | TopologyEndpointReference | None = None,
        endpoint_b: EndpointReference | TopologyEndpointReference | None = None,
        presentation_route: dict | None = None,
        presentation_layer_id: str = "default",
        command_id: UUID | None = None,
        correlation_id: UUID | None = None,
        causation_id: UUID | None = None,
    ) -> None:
        if not isinstance(connection_id, str) or not connection_id.strip():
            raise ValueError("connection_id must be a non-empty string.")
        if endpoint_a is not None:
            endpoint_a = _topology_endpoint(endpoint_a)
        if endpoint_b is not None:
            endpoint_b = _topology_endpoint(endpoint_b)
        if not isinstance(presentation_layer_id, str) or not presentation_layer_id.strip():
            raise ValueError("presentation_layer_id must be a non-empty string.")
        super().__init__(
            command_type=REMOVE_SIMPLE_WIRE,
            payload={
                "connection_id": connection_id.strip(),
                "endpoint_a": endpoint_a,
                "endpoint_b": endpoint_b,
                "presentation_route": None if presentation_route is None else dict(presentation_route),
                "presentation_layer_id": presentation_layer_id.strip(),
            },
            command_id=command_id or uuid4(),
            correlation_id=correlation_id,
            causation_id=causation_id,
        )

    @property
    def connection_id(self) -> str:
        return str(self.payload["connection_id"])

    def inverse(self) -> Command:
        endpoint_a = self.payload.get("endpoint_a")
        endpoint_b = self.payload.get("endpoint_b")
        if not isinstance(endpoint_a, TopologyEndpointReference) or not isinstance(endpoint_b, TopologyEndpointReference):
            raise ValueError(
                "A remove command needs topology endpoint snapshots to construct an inverse create command."
            )
        return CreateSimpleWireConnectionCommand(
            connection_id=self.connection_id,
            endpoint_a=endpoint_a,
            endpoint_b=endpoint_b,
            presentation_route=self.payload.get("presentation_route"),
            presentation_layer_id=self.payload.get("presentation_layer_id", "default"),
            correlation_id=self.correlation_id,
            causation_id=self.command_id,
        )



class ReconnectSimpleWireConnectionCommand(ReversibleCommand):
    """Reconnect one selected end of an existing Simple Wire."""

    def __init__(
        self, *, connection_id: str,
        source_endpoint: EndpointReference | TopologyEndpointReference,
        target_endpoint: EndpointReference | TopologyEndpointReference,
        end: str,
        replacement_endpoint: EndpointReference | TopologyEndpointReference,
        presentation_layer_id: str = "default",
        command_id: UUID | None = None,
        correlation_id: UUID | None = None,
        causation_id: UUID | None = None,
    ) -> None:
        if not isinstance(connection_id, str) or not connection_id.strip():
            raise ValueError("connection_id must be a non-empty string.")
        if end not in {"source", "target"}:
            raise ValueError("end must be 'source' or 'target'.")
        if not isinstance(presentation_layer_id, str) or not presentation_layer_id.strip():
            raise ValueError("presentation_layer_id must be a non-empty string.")
        source = _topology_endpoint(source_endpoint)
        target = _topology_endpoint(target_endpoint)
        replacement = _topology_endpoint(replacement_endpoint)
        if source == target:
            raise ValueError("Existing Simple Wire endpoints must be distinct.")
        if replacement == (source if end == "source" else target):
            raise ValueError("Replacement endpoint must differ from the selected endpoint.")
        super().__init__(
            command_type=RECONNECT_SIMPLE_WIRE,
            payload={
                "connection_id": connection_id.strip(),
                "source_endpoint": source,
                "target_endpoint": target,
                "end": end,
                "replacement_endpoint": replacement,
                "presentation_layer_id": presentation_layer_id.strip(),
            },
            command_id=command_id or uuid4(),
            correlation_id=correlation_id,
            causation_id=causation_id,
        )

    @property
    def connection_id(self) -> str:
        return str(self.payload["connection_id"])

    def inverse(self) -> Command:
        source = self.payload["source_endpoint"]
        target = self.payload["target_endpoint"]
        replacement = self.payload["replacement_endpoint"]
        return ReconnectSimpleWireConnectionCommand(
            connection_id=self.connection_id,
            source_endpoint=replacement if self.payload["end"] == "source" else source,
            target_endpoint=replacement if self.payload["end"] == "target" else target,
            end=self.payload["end"],
            replacement_endpoint=source if self.payload["end"] == "source" else target,
            presentation_layer_id=self.payload["presentation_layer_id"],
            correlation_id=self.correlation_id,
            causation_id=self.command_id,
        )

def _topology_endpoint(
    value: EndpointReference | TopologyEndpointReference,
) -> TopologyEndpointReference:
    if isinstance(value, TopologyEndpointReference):
        return value
    if isinstance(value, EndpointReference):
        if value.is_terminal:
            return TopologyEndpointReference.from_terminal(value)
        if value.is_bus:
            return TopologyEndpointReference.from_bus(value)
    raise TypeError(
        "Simple Wire endpoints must be terminal EndpointReference or "
        "TopologyEndpointReference values."
    )


__all__ = [
    "CREATE_SIMPLE_WIRE",
    "REMOVE_SIMPLE_WIRE",
    "RECONNECT_SIMPLE_WIRE",
    "CreateSimpleWireConnectionCommand",
    "ReconnectSimpleWireConnectionCommand",
    "RemoveSimpleWireConnectionCommand",
]
