# ============================================================
# File: core/application/services/electrical_connection_service.py
# GridForge V2 — Canonical electrical connection service
# Author: Subhendu Mishra
# ============================================================
"""Application use cases for connecting, disconnecting, and reconnecting Core terminals."""

from __future__ import annotations

from typing import Any

from ..command import Command
from ..commands.connection_commands import CONNECT_TERMINAL, DISCONNECT_TERMINAL, RECONNECT_TERMINAL, REPLACE_BRANCH_ENDPOINTS
from core.model import EndpointReference
from ..endpoint_resolver import EndpointResolver, resolve_terminal_reference
from ..errors import ResourceError, ValidationError
from ..results import ApplicationResult
from ..transaction import Transaction


class ElectricalConnectionService:
    """Own terminal connectivity orchestration without owning topology."""

    COMMAND_TYPES = frozenset({CONNECT_TERMINAL, DISCONNECT_TERMINAL, RECONNECT_TERMINAL, REPLACE_BRANCH_ENDPOINTS})

    def supports(self, command: Command) -> bool:
        return command.command_type in self.COMMAND_TYPES

    def execute(self, command: Command, context: Any, transaction: Transaction) -> ApplicationResult:
        if not isinstance(command, Command):
            raise TypeError("command must be a Command.")
        if not isinstance(transaction, Transaction):
            raise TypeError("transaction must be a Transaction.")
        if not self.supports(command):
            raise ValueError(f"Unsupported electrical connection command: {command.command_type}")
        if command.command_type == CONNECT_TERMINAL:
            return self._connect(command, context, transaction, operation="connect")
        if command.command_type == RECONNECT_TERMINAL:
            return self._connect(command, context, transaction, operation="reconnect")
        if command.command_type == REPLACE_BRANCH_ENDPOINTS:
            return self._replace_branch_endpoints(command, context, transaction)
        return self._disconnect(command, context, transaction)

    def _connect(self, command: Command, context: Any, transaction: Transaction, *, operation: str) -> ApplicationResult:
        terminal_ref = command.payload["terminal"]
        target_ref = command.payload["target"]
        terminal = self._resolve_terminal(context, terminal_ref)
        target = EndpointResolver.resolve(context, target_ref)
        previous = terminal.endpoint

        if operation == "connect" and previous is not None and previous is not target:
            raise ValidationError(
                code="TERMINAL_ALREADY_CONNECTED",
                message=(
                    "Terminal already has an electrical endpoint. "
                    "Use ReconnectTerminalCommand to replace an existing connection."
                ),
                details={
                    "equipment_id": terminal_ref.object_id,
                    "terminal_role": terminal_ref.terminal_role,
                    "operation": operation,
                },
            )

        if previous is target:
            return ApplicationResult.success_result(
                message=f"Terminal {terminal_ref} already targets the requested endpoint.",
                metadata=self._metadata(terminal_ref, target_ref, terminal, target, operation, changed=False),
            )

        # Register compensation before the first mutation. _set_endpoint()
        # also invalidates the Network topology; if that invalidation raises
        # after Terminal.attach(), the outer transaction must still be able
        # to restore the original endpoint.
        transaction.record_undo(
            lambda terminal=terminal, previous=previous, context=context: self._restore_endpoint(
                context, terminal, previous
            )
        )
        self._set_endpoint(context, terminal, target)
        return ApplicationResult.success_result(
            message=f"Terminal {terminal_ref} {operation}ed.",
            metadata=self._metadata(terminal_ref, target_ref, terminal, target, operation, changed=True),
        )

    def _replace_branch_endpoints(
        self, command: Command, context: Any, transaction: Transaction
    ) -> ApplicationResult:
        """Validate both endpoint changes, then commit them as one transaction."""
        payload = command.payload
        from_terminal = self._resolve_terminal(context, payload["from_terminal"])
        to_terminal = self._resolve_terminal(context, payload["to_terminal"])
        if from_terminal.owner is not to_terminal.owner:
            raise ValidationError(
                code="BRANCH_OWNER_MISMATCH",
                message="FROM and TO terminals must belong to the same Line/Cable object.",
                details={},
            )
        owner = from_terminal.owner
        if str(getattr(owner, "element_type", "")).strip().lower() not in {"line", "cable"}:
            raise ValidationError(
                code="UNSUPPORTED_BRANCH_TYPE",
                message="Paired endpoint replacement is restricted to Line and Cable.",
                details={"branch_id": getattr(owner, "id", None)},
            )
        if from_terminal.role != "FROM" or to_terminal.role != "TO":
            raise ValidationError(
                code="INVALID_BRANCH_TERMINAL_ROLES",
                message="Explicit terminal selectors must be FROM then TO.",
                details={"from_role": from_terminal.role, "to_role": to_terminal.role},
            )
        previous_from = from_terminal.endpoint
        previous_to = to_terminal.endpoint
        if previous_from is None or previous_to is None:
            raise ValidationError(
                code="BRANCH_ENDPOINTS_INCOMPLETE",
                message="Both existing branch endpoints must be connected before replacement.",
                details={"branch_id": owner.id},
            )
        if str(getattr(previous_from, "id", "")) != payload["expected_from_endpoint_id"]:
            raise ValidationError(
                code="BRANCH_ENDPOINT_STALE",
                message="The existing FROM endpoint changed after the replacement preview.",
                details={"branch_id": owner.id, "terminal_role": "FROM"},
            )
        if str(getattr(previous_to, "id", "")) != payload["expected_to_endpoint_id"]:
            raise ValidationError(
                code="BRANCH_ENDPOINT_STALE",
                message="The existing TO endpoint changed after the replacement preview.",
                details={"branch_id": owner.id, "terminal_role": "TO"},
            )
        target_from = EndpointResolver.resolve(context, payload["target_from"])
        target_to = EndpointResolver.resolve(context, payload["target_to"])
        if target_from is target_to:
            raise ValidationError(
                code="DUPLICATE_BRANCH_ENDPOINT",
                message="A Line/Cable replacement requires two distinct electrical endpoints.",
                details={"branch_id": owner.id},
            )
        if target_from is previous_from and target_to is previous_to:
            return ApplicationResult.success_result(
                message=f"Line/Cable {owner.id} already uses the requested endpoints.",
                metadata={
                    "branch_id": owner.id, "branch_type": owner.element_type,
                    "changed": False, "atomic": True,
                },
            )
        from_terminal._validate_endpoint(target_from)
        to_terminal._validate_endpoint(target_to)
        network = getattr(context, "network", None)
        if network is None:
            raise ResourceError(
                code="NETWORK_CONTEXT_MISSING",
                message="Application context does not expose the canonical Core Network.",
                details={},
            )
        # Both resolved targets are Network-owned. Validate ownership tokens
        # before either authoritative Terminal is changed.
        for terminal, endpoint, role in (
            (from_terminal, target_from, "FROM"),
            (to_terminal, target_to, "TO"),
        ):
            terminal_token = getattr(terminal, "_network_token", None)
            endpoint_token = getattr(endpoint, "_gridforge_network_token", None)
            if terminal_token is not None and endpoint_token is not terminal_token:
                raise ValidationError(
                    code="ENDPOINT_NETWORK_MISMATCH",
                    message=f"Replacement {role} endpoint belongs to a different Network.",
                    details={"branch_id": owner.id, "terminal_role": role},
                )
        try:
            from_terminal.attach(target_from)
            to_terminal.attach(target_to)
            network.invalidate_topology()
        except BaseException:
            # Keep the pair atomic even if a Core Terminal rejects an attach.
            from_terminal.attach(previous_from)
            to_terminal.attach(previous_to)
            network.invalidate_topology()
            raise
        def restore_pair() -> None:
            from_terminal.attach(previous_from)
            to_terminal.attach(previous_to)
            network.invalidate_topology()
        transaction.record_undo(restore_pair)
        return ApplicationResult.success_result(
            message=f"Both endpoints of {owner.element_type} {owner.id} were replaced atomically.",
            metadata={
                "branch_id": owner.id,
                "branch_type": owner.element_type,
                "changed": True,
                "atomic": True,
                "from": {
                    "terminal": dict(payload["from_terminal"].to_mapping()),
                    "previous_endpoint_id": previous_from.id,
                    "target_endpoint": dict(payload["target_from"].to_mapping()),
                },
                "to": {
                    "terminal": dict(payload["to_terminal"].to_mapping()),
                    "previous_endpoint_id": previous_to.id,
                    "target_endpoint": dict(payload["target_to"].to_mapping()),
                },
                "electrical_configuration_preserved": True,
            },
        )

    def _disconnect(self, command: Command, context: Any, transaction: Transaction) -> ApplicationResult:
        terminal_ref = command.payload["terminal"]
        expected_target = command.payload.get("expected_target")
        terminal = self._resolve_terminal(context, terminal_ref)
        current = terminal.endpoint

        if current is None:
            return ApplicationResult.success_result(
                message=f"Terminal {terminal_ref} is already disconnected.",
                metadata=self._metadata(terminal_ref, expected_target, terminal, None, "disconnect", changed=False),
            )

        if expected_target is not None:
            expected = EndpointResolver.resolve(context, expected_target)
            if current is not expected:
                raise ValidationError(
                    code="ENDPOINT_MISMATCH",
                    message="Terminal is not attached to the expected endpoint.",
                    details={"equipment_id": terminal_ref.object_id, "terminal_role": terminal_ref.terminal_role},
                )

        # As in connect/reconnect, compensation must exist before detach or
        # topology invalidation can partially complete.
        transaction.record_undo(
            lambda terminal=terminal, current=current, context=context: self._restore_endpoint(
                context, terminal, current
            )
        )
        self._set_endpoint(context, terminal, None)
        return ApplicationResult.success_result(
            message=f"Terminal {terminal_ref} disconnected.",
            metadata=self._metadata(terminal_ref, expected_target, terminal, current, "disconnect", changed=True),
        )

    @staticmethod
    def _resolve_terminal(context: Any, reference: EndpointReference) -> Any:
        if not isinstance(reference, EndpointReference) or not reference.is_terminal:
            raise ValidationError(
                code="INVALID_TERMINAL_REFERENCE",
                message="Electrical connection source must be a terminal EndpointReference.",
                details={},
            )
        return resolve_terminal_reference(context, reference)

    @staticmethod
    def _set_endpoint(context: Any, terminal: Any, endpoint: Any | None) -> None:
        # Resolve the authoritative Network before touching Core terminal state.
        # A missing context dependency must fail without leaving a partial mutation.
        network = getattr(context, "network", None)
        if network is None:
            raise ResourceError(
                code="NETWORK_CONTEXT_MISSING",
                message="Application context does not expose the canonical Core Network.",
                details={},
            )
        if endpoint is None:
            terminal.detach()
        else:
            terminal.attach(endpoint)
        network.invalidate_topology()

    @classmethod
    def _restore_endpoint(cls, context: Any, terminal: Any, endpoint: Any | None) -> None:
        cls._set_endpoint(context, terminal, endpoint)

    @staticmethod
    def _metadata(
        terminal_ref: EndpointReference,
        target_ref: EndpointReference | None,
        terminal: Any,
        target: Any | None,
        operation: str,
        *,
        changed: bool,
    ) -> dict[str, Any]:
        return {
            "connection_operation": operation,
            "connection_changed": changed,
            "terminal": dict(terminal_ref.to_mapping()),
            "target": dict(target_ref.to_mapping()) if target_ref is not None else None,
            "equipment_id": str(getattr(getattr(terminal, "owner", None), "id", terminal_ref.object_id)),
            "terminal_role": str(getattr(terminal, "role", terminal_ref.terminal_role)),
            "target_object_id": getattr(target, "id", None),
        }


class ElectricalConnectionCommandHandlers:
    """Bind electrical connection commands to the canonical Application service."""

    def __init__(self, service: ElectricalConnectionService | None = None) -> None:
        self._service = service or ElectricalConnectionService()

    def handlers(self) -> dict[str, Any]:
        return {
            CONNECT_TERMINAL: self.connect,
            DISCONNECT_TERMINAL: self.disconnect,
            RECONNECT_TERMINAL: self.reconnect,
            REPLACE_BRANCH_ENDPOINTS: self.replace_branch_endpoints,
        }

    def connect(self, command: Command, context: Any, transaction: Transaction) -> ApplicationResult:
        return self._service.execute(command, context, transaction)

    def replace_branch_endpoints(self, command: Command, context: Any, transaction: Transaction) -> ApplicationResult:
        return self._service.execute(command, context, transaction)

    def disconnect(self, command: Command, context: Any, transaction: Transaction) -> ApplicationResult:
        return self._service.execute(command, context, transaction)

    def reconnect(self, command: Command, context: Any, transaction: Transaction) -> ApplicationResult:
        return self._service.execute(command, context, transaction)


__all__ = ["ElectricalConnectionService", "ElectricalConnectionCommandHandlers"]
