"""Application-owned transactional mutation of the physical conductor graph."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from core.network.phase_domain_conductor_network import PhaseDomainConductorNode, PhaseDomainConnection
from ..command import Command
from ..errors import ResourceError, ValidationError
from ..results import ApplicationResult
from ..transaction import Transaction
import math

from core.network.phase_domain_conductor_network import (
    PhaseDomainNodeKind,
    PhaseDomainConnectionKind,
)
from ..commands.phase_domain_conductor_commands import SetPhaseDomainEarthDomainCommand
\nfrom ..commands.phase_domain_conductor_commands import (
    CREATE_PHASE_DOMAIN_NODE, UPDATE_PHASE_DOMAIN_NODE, REMOVE_PHASE_DOMAIN_NODE,
    CREATE_PHASE_DOMAIN_CONNECTION, UPDATE_PHASE_DOMAIN_CONNECTION, REMOVE_PHASE_DOMAIN_CONNECTION,
    SET_PHASE_DOMAIN_EARTH_DOMAIN,
)


def build_instrument_primary_earth_command(
    network: Any,
    *,
    equipment_id: str,
    primary_terminal_role: str,
    local_earth_node_id: str,
    earth_reference_node_id: str,
    electrode_impedance_ohm: complex | float,
    earth_return_impedance_ohm: complex | float,
    evidence_reference: str,
) -> SetPhaseDomainEarthDomainCommand:
    """Prepare an explicit, reversible PT/CVT primary-neutral earth domain.

    The primary terminal must already exist as exactly one N-role node in the
    current canonical SLD-derived conductor snapshot. This helper never
    assigns a phase, neutral, Bus, earth reference, or impedance by inference.
    The caller supplies the local-earth identity, global earth-reference
    identity, both impedances in ohms, and commissioning evidence reference.
    """
    if network is None or not callable(getattr(network, "get_by_identity", None)):
        raise TypeError("An authoritative Core Network is required.")
    for value, name in (
        (equipment_id, "equipment_id"),
        (primary_terminal_role, "primary_terminal_role"),
        (local_earth_node_id, "local_earth_node_id"),
        (earth_reference_node_id, "earth_reference_node_id"),
        (evidence_reference, "evidence_reference"),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string.")
    equipment_id = equipment_id.strip()
    primary_terminal_role = primary_terminal_role.strip()
    local_earth_node_id = local_earth_node_id.strip()
    earth_reference_node_id = earth_reference_node_id.strip()
    evidence_reference = evidence_reference.strip()

    device = network.get_by_identity(equipment_id)
    equipment_type = str(getattr(device, "TYPE", "")).strip().lower()
    allowed_roles = {
        "pt": frozenset({"primary_a", "primary_b"}),
        "cvt": frozenset({"H1", "H2"}),
    }
    if equipment_type not in allowed_roles or primary_terminal_role not in allowed_roles[equipment_type]:
        raise ValueError("Primary-earth binding supports only an exact PT/CVT primary terminal identity.")
    if local_earth_node_id in {item.node_id for item in network.phase_domain_nodes}:
        raise ValueError("The requested local-earth node identity is already registered.")

    builder = getattr(network, "build_phase_domain_conductor_snapshot", None)
    if not callable(builder):
        raise ValueError("The Network cannot provide its canonical phase-domain conductor snapshot.")
    snapshot = builder()
    primary_nodes = tuple(
        item for item in snapshot.nodes
        if item.kind is PhaseDomainNodeKind.EQUIPMENT_TERMINAL
        and item.equipment_id == equipment_id
        and item.terminal_role == primary_terminal_role
        and item.conductor_role == "N"
        and item.topology_reference is not None
        and item.topology_reference.is_terminal
    )
    if len(primary_nodes) != 1:
        raise ValueError(
            "Primary-earth binding requires exactly one explicitly declared N-role PT/CVT primary terminal node; "
            f"found {len(primary_nodes)} for {equipment_id}:{primary_terminal_role}."
        )
    earth_references = tuple(
        item for item in network.phase_domain_nodes
        if item.node_id == earth_reference_node_id
        and item.kind is PhaseDomainNodeKind.EARTH_REFERENCE
    )
    if len(earth_references) != 1:
        raise ValueError("The supplied global earth-reference identity is missing or is not an EARTH_REFERENCE node.")

    def impedance(value: complex | float, name: str) -> complex:
        if isinstance(value, bool) or not isinstance(value, (int, float, complex)):
            raise TypeError(f"{name} must be a real or complex impedance in ohms.")
        result = complex(value)
        if not math.isfinite(result.real) or not math.isfinite(result.imag) or result.real < 0.0:
            raise ValueError(f"{name} must be finite and have non-negative resistance.")
        return result

    electrode = impedance(electrode_impedance_ohm, "electrode_impedance_ohm")
    return_impedance = impedance(earth_return_impedance_ohm, "earth_return_impedance_ohm")
    provenance = f"INSTRUMENT-PRIMARY-EARTH:{equipment_type.upper()}:{equipment_id}:{primary_terminal_role}:{evidence_reference}"
    earth_node = PhaseDomainConductorNode(
        node_id=local_earth_node_id,
        kind=PhaseDomainNodeKind.EARTH_NODE,
        conductor_role="EARTH",
        source_reference=provenance,
    )
    electrode_edge = PhaseDomainConnection(
        connection_id=f"{local_earth_node_id}:electrode",
        kind=PhaseDomainConnectionKind.GROUND_ELECTRODE,
        from_node_id=primary_nodes[0].node_id,
        to_node_id=local_earth_node_id,
        impedance_ohm=electrode,
        source_reference=f"{provenance}:ELECTRODE",
    )
    return_edge = PhaseDomainConnection(
        connection_id=f"{local_earth_node_id}:earth-return",
        kind=PhaseDomainConnectionKind.EARTH_RETURN,
        from_node_id=local_earth_node_id,
        to_node_id=earth_reference_node_id,
        impedance_ohm=return_impedance,
        source_reference=f"{provenance}:RETURN",
    )
    return SetPhaseDomainEarthDomainCommand(
        node=earth_node,
        connections=(electrode_edge, return_edge),
        expected_node=None,
        expected_connections=(),
    )


class PhaseDomainConductorNetworkService:
    """Own transactional graph mutations; Core remains authoritative for validation."""

    COMMAND_TYPES = frozenset({
        CREATE_PHASE_DOMAIN_NODE, UPDATE_PHASE_DOMAIN_NODE, REMOVE_PHASE_DOMAIN_NODE,
        CREATE_PHASE_DOMAIN_CONNECTION, UPDATE_PHASE_DOMAIN_CONNECTION, REMOVE_PHASE_DOMAIN_CONNECTION,
        SET_PHASE_DOMAIN_EARTH_DOMAIN,
    })

    def supports(self, command: Command) -> bool:
        return isinstance(command, Command) and command.command_type in self.COMMAND_TYPES

    @staticmethod
    def _network(context: Any) -> Any:
        network = getattr(context, "network", None)
        if network is None:
            raise ResourceError(
                code="NETWORK_CONTEXT_MISSING",
                message="Application context does not expose the canonical Core Network.",
                details={},
            )
        return network

    def execute(self, command: Command, context: Any, transaction: Transaction) -> ApplicationResult:
        if not isinstance(command, Command):
            raise TypeError("command must be a Command.")
        if not isinstance(transaction, Transaction):
            raise TypeError("transaction must be a Transaction.")
        if not self.supports(command):
            raise ValueError(f"Unsupported phase-domain graph command: {command.command_type}.")
        network = self._network(context)
        payload = command.payload

        if command.command_type == SET_PHASE_DOMAIN_EARTH_DOMAIN:
            node = payload.get("node")
            connections = payload.get("connections")
            expected_node = payload.get("expected_node")
            expected_connections = payload.get("expected_connections")
            try:
                previous_node, previous_connections = network.replace_phase_domain_earth_domain(
                    node=node,
                    connections=connections,
                    expected_node=expected_node,
                    expected_connections=expected_connections,
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValidationError(
                    code="PHASE_DOMAIN_EARTH_DOMAIN_REPLACEMENT_FAILED",
                    message=str(exc),
                    details={"node_id": getattr(node or expected_node, "node_id", None)},
                ) from exc
            transaction.record_undo(
                lambda network=network, node=node, connections=connections,
                       previous_node=previous_node, previous_connections=previous_connections:
                    network.replace_phase_domain_earth_domain(
                        node=previous_node,
                        connections=previous_connections,
                        expected_node=node,
                        expected_connections=connections,
                    )
            )
            operation = "remove" if node is None else ("create" if expected_node is None else "replace")
            return ApplicationResult.success_result(
                value={"node": node, "connections": connections},
                message=f"Local earth domain {operation} completed atomically.",
                metadata={
                    "node_id": getattr(node or expected_node, "node_id", None),
                    "connection_ids": tuple(item.connection_id for item in connections),
                    "operation": operation,
                },
            )

        if command.command_type == CREATE_PHASE_DOMAIN_NODE:
            node = payload.get("node")
            if not isinstance(node, PhaseDomainConductorNode):
                raise ValidationError(code="INVALID_PHASE_DOMAIN_NODE", message="A typed phase-domain node is required.", details={})
            try:
                network.add_phase_domain_node(node)
            except (TypeError, ValueError) as exc:
                raise ValidationError(code="INVALID_PHASE_DOMAIN_NODE", message=str(exc), details={"node_id": node.node_id}) from exc
            transaction.record_undo(lambda node_id=node.node_id, network=network: network.remove_phase_domain_node(node_id))
            return ApplicationResult.success_result(value=node, message=f"Phase-domain node {node.node_id} created.",
                                                    metadata={"node_id": node.node_id, "operation": "create"})

        if command.command_type == UPDATE_PHASE_DOMAIN_NODE:
            node = payload.get("node")
            previous = payload.get("previous")
            if not isinstance(node, PhaseDomainConductorNode) or not isinstance(previous, PhaseDomainConductorNode):
                raise ValidationError(code="INVALID_PHASE_DOMAIN_NODE_UPDATE", message="Updated and previous typed node snapshots are required.", details={})
            try:
                current = next((item for item in network.phase_domain_nodes if item.node_id == node.node_id), None)
                if current != previous:
                    raise ValueError("Node changed since the edit snapshot was captured.")
                replaced = network.replace_phase_domain_node(node)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValidationError(code="PHASE_DOMAIN_NODE_UPDATE_FAILED", message=str(exc), details={"node_id": node.node_id}) from exc
            transaction.record_undo(lambda old=replaced, network=network: network.replace_phase_domain_node(old))
            return ApplicationResult.success_result(value=node, message=f"Phase-domain node {node.node_id} updated.",
                metadata={"node_id": node.node_id, "operation": "update"})

        if command.command_type == REMOVE_PHASE_DOMAIN_NODE:
            node_id = str(payload["node_id"])
            node = next((item for item in network.phase_domain_nodes if item.node_id == node_id), None)
            if node is None:
                raise ResourceError(code="PHASE_DOMAIN_NODE_NOT_FOUND", message=f"Phase-domain node not found: {node_id}", details={"node_id": node_id})
            expected = payload.get("node")
            if expected is not None and expected != node:
                raise ValidationError(code="PHASE_DOMAIN_NODE_SNAPSHOT_MISMATCH", message="Node snapshot does not match the registered node.", details={"node_id": node_id})
            try:
                removed = network.remove_phase_domain_node(node_id)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValidationError(code="PHASE_DOMAIN_NODE_REMOVE_FAILED", message=str(exc), details={"node_id": node_id}) from exc
            transaction.record_undo(lambda node=removed, network=network: network.add_phase_domain_node(node))
            return ApplicationResult.success_result(value=removed, message=f"Phase-domain node {node_id} removed.",
                                                    metadata={"node_id": node_id, "operation": "remove"})

        if command.command_type == CREATE_PHASE_DOMAIN_CONNECTION:
            connection = payload.get("connection")
            if not isinstance(connection, PhaseDomainConnection):
                raise ValidationError(code="INVALID_PHASE_DOMAIN_CONNECTION", message="A typed phase-domain connection is required.", details={})
            try:
                network.add_phase_domain_connection(connection)
            except (TypeError, ValueError) as exc:
                raise ValidationError(code="INVALID_PHASE_DOMAIN_CONNECTION", message=str(exc), details={"connection_id": connection.connection_id}) from exc
            transaction.record_undo(lambda connection_id=connection.connection_id, network=network: network.remove_phase_domain_connection(connection_id))
            return ApplicationResult.success_result(value=connection, message=f"Phase-domain connection {connection.connection_id} created.",
                                                    metadata={"connection_id": connection.connection_id, "operation": "create"})

        if command.command_type == UPDATE_PHASE_DOMAIN_CONNECTION:
            connection = payload.get("connection")
            previous = payload.get("previous")
            if not isinstance(connection, PhaseDomainConnection) or not isinstance(previous, PhaseDomainConnection):
                raise ValidationError(code="INVALID_PHASE_DOMAIN_CONNECTION_UPDATE", message="Updated and previous typed segment snapshots are required.", details={})
            try:
                current = next((item for item in network.phase_domain_connections if item.connection_id == connection.connection_id), None)
                if current != previous:
                    raise ValueError("Segment changed since the edit snapshot was captured.")
                replaced = network.replace_phase_domain_connection(connection)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValidationError(code="PHASE_DOMAIN_CONNECTION_UPDATE_FAILED", message=str(exc), details={"connection_id": connection.connection_id}) from exc
            transaction.record_undo(lambda old=replaced, network=network: network.replace_phase_domain_connection(old))
            return ApplicationResult.success_result(value=connection, message=f"Phase-domain segment {connection.connection_id} updated.",
                metadata={"connection_id": connection.connection_id, "operation": "update"})

        connection_id = str(payload["connection_id"])
        connection = next((item for item in network.phase_domain_connections if item.connection_id == connection_id), None)
        if connection is None:
            raise ResourceError(code="PHASE_DOMAIN_CONNECTION_NOT_FOUND", message=f"Phase-domain connection not found: {connection_id}", details={"connection_id": connection_id})
        expected = payload.get("connection")
        if expected is not None and expected != connection:
            raise ValidationError(code="PHASE_DOMAIN_CONNECTION_SNAPSHOT_MISMATCH", message="Connection snapshot does not match the registered connection.", details={"connection_id": connection_id})
        removed = network.remove_phase_domain_connection(connection_id)
        transaction.record_undo(lambda connection=removed, network=network: network.add_phase_domain_connection(connection))
        return ApplicationResult.success_result(value=removed, message=f"Phase-domain connection {connection_id} removed.",
                                                metadata={"connection_id": connection_id, "operation": "remove"})


class PhaseDomainConductorNetworkCommandHandlers:
    def __init__(self, service: PhaseDomainConductorNetworkService | None = None) -> None:
        self._service = service or PhaseDomainConductorNetworkService()

    def handlers(self) -> Mapping[str, Any]:
        return {
            CREATE_PHASE_DOMAIN_NODE: self.execute,
            UPDATE_PHASE_DOMAIN_NODE: self.execute,
            REMOVE_PHASE_DOMAIN_NODE: self.execute,
            CREATE_PHASE_DOMAIN_CONNECTION: self.execute,
            UPDATE_PHASE_DOMAIN_CONNECTION: self.execute,
            REMOVE_PHASE_DOMAIN_CONNECTION: self.execute,
            SET_PHASE_DOMAIN_EARTH_DOMAIN: self.execute,
        }

    def execute(self, command: Command, context: Any, transaction: Transaction) -> ApplicationResult:
        return self._service.execute(command, context, transaction)


__all__ = ["build_instrument_primary_earth_command", "PhaseDomainConductorNetworkService", "PhaseDomainConductorNetworkCommandHandlers"]
