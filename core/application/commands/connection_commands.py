# ============================================================
# File: core/application/commands/connection_commands.py
# GridForge V2 — Canonical electrical connection commands
# Author: Subhendu Mishra
# ============================================================

"""Immutable Application commands for electrical terminal connectivity."""

from __future__ import annotations

from uuid import UUID, uuid4

from ..command import Command
from core.model import EndpointReference


CONNECT_TERMINAL = "model.connect_terminal"
DISCONNECT_TERMINAL = "model.disconnect_terminal"
RECONNECT_TERMINAL = "model.reconnect_terminal"
REPLACE_BRANCH_ENDPOINTS = "model.replace_branch_endpoints"


class ConnectTerminalCommand(Command):
    """Attach one canonical Core terminal to an electrical endpoint."""

    def __init__(self, *, terminal: EndpointReference, target: EndpointReference, command_id: UUID | None = None, correlation_id: UUID | None = None, causation_id: UUID | None = None) -> None:
        if not isinstance(terminal, EndpointReference) or not terminal.is_terminal:
            raise TypeError("terminal must be a terminal EndpointReference.")
        if not isinstance(target, EndpointReference):
            raise TypeError("target must be an EndpointReference.")
        super().__init__(command_type=CONNECT_TERMINAL, payload={"terminal": terminal, "target": target}, command_id=command_id or uuid4(), correlation_id=correlation_id, causation_id=causation_id)


class ReconnectTerminalCommand(Command):
    """Replace one terminal's existing endpoint with a new endpoint."""

    def __init__(self, *, terminal: EndpointReference, target: EndpointReference, command_id: UUID | None = None, correlation_id: UUID | None = None, causation_id: UUID | None = None) -> None:
        if not isinstance(terminal, EndpointReference) or not terminal.is_terminal:
            raise TypeError("terminal must be a terminal EndpointReference.")
        if not isinstance(target, EndpointReference):
            raise TypeError("target must be an EndpointReference.")
        super().__init__(command_type=RECONNECT_TERMINAL, payload={"terminal": terminal, "target": target}, command_id=command_id or uuid4(), correlation_id=correlation_id, causation_id=causation_id)


class ReplaceBranchEndpointsCommand(Command):
    """Atomically replace both explicit endpoints of an existing Line or Cable.

    Expected endpoint IDs provide optimistic concurrency protection. The
    command never changes branch identity or engineering parameters.
    """

    def __init__(
        self, *,
        from_terminal: EndpointReference,
        to_terminal: EndpointReference,
        expected_from_endpoint_id: str,
        expected_to_endpoint_id: str,
        target_from: EndpointReference,
        target_to: EndpointReference,
        command_id: UUID | None = None,
        correlation_id: UUID | None = None,
        causation_id: UUID | None = None,
    ) -> None:
        for label, value in (
            ("from_terminal", from_terminal),
            ("to_terminal", to_terminal),
            ("target_from", target_from),
            ("target_to", target_to),
        ):
            if not isinstance(value, EndpointReference):
                raise TypeError(f"{label} must be an EndpointReference.")
        if not from_terminal.is_terminal or not to_terminal.is_terminal:
            raise TypeError("Branch FROM and TO selectors must be terminal references.")
        if from_terminal == to_terminal:
            raise ValueError("Branch FROM and TO terminal references must be distinct.")
        if target_from == target_to:
            raise ValueError("Replacement FROM and TO endpoints must be distinct.")
        for label, value in (
            ("expected_from_endpoint_id", expected_from_endpoint_id),
            ("expected_to_endpoint_id", expected_to_endpoint_id),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{label} must be a non-empty canonical endpoint ID.")
        if from_terminal.object_id != to_terminal.object_id:
            raise ValueError("Both terminal references must belong to the same branch.")
        if from_terminal.equipment_type != to_terminal.equipment_type or from_terminal.equipment_type.value not in {"line", "cable"}:
            raise ValueError("Paired endpoint replacement is supported only for one Line or Cable.")
        if {from_terminal.terminal_role, to_terminal.terminal_role} != {"FROM", "TO"}:
            raise ValueError("Branch terminal roles must be exactly FROM and TO.")
        super().__init__(
            command_type=REPLACE_BRANCH_ENDPOINTS,
            payload={
                "from_terminal": from_terminal,
                "to_terminal": to_terminal,
                "expected_from_endpoint_id": expected_from_endpoint_id.strip(),
                "expected_to_endpoint_id": expected_to_endpoint_id.strip(),
                "target_from": target_from,
                "target_to": target_to,
            },
            command_id=command_id or uuid4(),
            correlation_id=correlation_id,
            causation_id=causation_id,
        )


class DisconnectTerminalCommand(Command):
    """Detach one canonical Core terminal."""

    def __init__(self, *, terminal: EndpointReference, expected_target: EndpointReference | None = None, command_id: UUID | None = None, correlation_id: UUID | None = None, causation_id: UUID | None = None) -> None:
        if not isinstance(terminal, EndpointReference) or not terminal.is_terminal:
            raise TypeError("terminal must be a terminal EndpointReference.")
        if expected_target is not None and not isinstance(expected_target, EndpointReference):
            raise TypeError("expected_target must be an EndpointReference or None.")
        super().__init__(command_type=DISCONNECT_TERMINAL, payload={"terminal": terminal, "expected_target": expected_target}, command_id=command_id or uuid4(), correlation_id=correlation_id, causation_id=causation_id)


__all__ = [
    "CONNECT_TERMINAL", "DISCONNECT_TERMINAL", "RECONNECT_TERMINAL",
    "REPLACE_BRANCH_ENDPOINTS", "ConnectTerminalCommand",
    "DisconnectTerminalCommand", "ReconnectTerminalCommand",
    "ReplaceBranchEndpointsCommand",
]
