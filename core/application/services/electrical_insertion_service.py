# ============================================================
# GridForge V2 — Electrical Equipment Insertion Service
# ============================================================

"""Application transaction service for series equipment insertion."""

from __future__ import annotations

from collections.abc import Callable, Mapping
import math
from typing import Any

from core.model import EndpointReference
from core.model.endpoint_reference import EquipmentType
from core.network import EndpointCompatibility, EndpointCompatibilityError

from ..command import Command
from ..commands.breaker_commands import CreateBreakerCommand
from ..commands.connection_commands import ConnectTerminalCommand
from ..commands.measurement_commands import (
    CreateCapacitiveVoltageTransformerCommand,
    CreateCurrentTransformerCommand,
)
from ..commands.pt_commands import CreatePTCommand
from ..commands.model_commands import (
    CreateCableCommand,
    CreateDisconnectorCommand,
    CreateLineCommand,
    CreateTransformerCommand,
)
from ..commands.simple_wire_commands import CreateSimpleWireConnectionCommand, RemoveSimpleWireConnectionCommand
from ..errors import ValidationError
from ..endpoint_resolver import EndpointResolver
from ..results import ApplicationResult
from ..transaction import Transaction
from .insertion_contract import INSERTION_CONTRACTS, InsertionContract

CommandExecutor = Callable[[Command, Transaction], ApplicationResult[Any]]


_CREATION_ALLOWED_FIELDS: dict[str, frozenset[str]] = {
    "breaker": frozenset({
        "name", "in_service", "closed", "failed", "voltage_kv", "current_a",
        "interrupting_ka", "presentation_x", "presentation_y",
    }),
    "disconnector": frozenset({
        "voltage_kv", "rated_current_a", "operating_time", "closed", "in_service",
        "name", "presentation_x", "presentation_y",
    }),
    "transformer": frozenset({
        "r", "x", "b", "impedance_basis", "impedance_base_mva",
        "impedance_base_voltage_kv", "tap", "shift", "name", "rate_mva",
        "presentation_x", "presentation_y",
    }),
    "line": frozenset({
        "name", "resistance_ohm", "reactance_ohm", "shunt_susceptance_siemens",
        "zero_sequence_resistance_ohm", "zero_sequence_reactance_ohm",
        "conductor_system", "rate_mva", "presentation_x", "presentation_y",
    }),
    "cable": frozenset({
        "name", "length_km", "rated_voltage_kv", "rated_current_a",
        "r1_ohm_per_km", "x1_ohm_per_km", "b1_us_per_km",
        "r0_ohm_per_km", "x0_ohm_per_km", "b0_us_per_km",
        "thermal_limit_mva", "conductor_count", "in_service",
        "conductor_system", "presentation_x", "presentation_y",
    }),
    "current_transformer": frozenset({
        "name", "primary_rated_current_a", "secondary_rated_current_a", "burden_va",
        "accuracy_class", "frequency_hz", "polarity", "in_service",
        "presentation_x", "presentation_y",
    }),
    "potential_transformer": frozenset({
        "name", "primary_voltage_kv", "secondary_voltage_v", "accuracy_class",
        "burden_va", "phase_displacement_deg", "in_service",
        "presentation_x", "presentation_y",
    }),
    "cvt": frozenset({
        "name", "rated_primary_voltage_kv", "rated_secondary_voltage_v",
        "accuracy_class", "rated_burden_va", "polarity", "frequency_hz",
        "in_service", "presentation_x", "presentation_y",
    }),
}

_CREATION_REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "breaker": (),
    "disconnector": ("voltage_kv", "rated_current_a"),
    "transformer": ("r", "x", "impedance_basis", "impedance_base_voltage_kv"),
    "line": ("resistance_ohm", "reactance_ohm"),
    "cable": ("length_km", "r1_ohm_per_km", "x1_ohm_per_km"),
    "current_transformer": (),
    "potential_transformer": (),
    "cvt": (),
}


class ElectricalInsertionService:
    """Own the complete Application-side insertion workflow.

    Core topology remains owned by Network/ConnectivityStore. SLD mutation is
    coordinated by Application's pre-commit hook from the returned immutable
    insertion metadata.
    """

    def __init__(self, *, command_executor: CommandExecutor) -> None:
        if not callable(command_executor):
            raise TypeError("command_executor must be callable.")
        self._command_executor = command_executor

    @staticmethod
    def _core_equipment_type(equipment_type: str) -> EquipmentType:
        """Translate insertion catalogue families to canonical Core TYPE values."""
        aliases = {
            "current_transformer": "ct",
            "potential_transformer": "pt",
            "cvt": "cvt",
        }
        normalized = str(equipment_type).strip().lower()
        return EquipmentType(aliases.get(normalized, normalized))

    @staticmethod
    def _route_endpoint_matches_core(
        descriptor: Any,
        endpoint: EndpointReference,
    ) -> bool:
        """Compare an SLD endpoint descriptor with canonical Core identity.

        SLD node IDs and renderer-resolved terminal-point IDs are deliberately
        excluded: neither is electrical endpoint identity.
        """
        if not isinstance(descriptor, Mapping):
            return False
        kind = str(descriptor.get("kind", "")).strip().lower()
        if endpoint.is_bus:
            return (
                kind == "bus"
                and descriptor.get("bus_id") == endpoint.object_id
                and descriptor.get("attachment_id") == endpoint.attachment_id
            )
        if endpoint.is_terminal:
            return (
                kind == "equipment"
                and descriptor.get("equipment_id") == endpoint.object_id
                and descriptor.get("terminal_role") == endpoint.terminal_role
            )
        return False

    def execute(
        self,
        command: Command,
        context: Any,
        transaction: Transaction,
    ) -> ApplicationResult[Any]:
        if not isinstance(transaction, Transaction):
            raise TypeError("transaction must be a Transaction.")
        network = getattr(context, "network", None)
        if network is None:
            raise RuntimeError("Electrical insertion requires the canonical Network.")

        payload = command.payload
        equipment_type = str(payload["equipment_type"]).strip().lower()
        contract = INSERTION_CONTRACTS.get(equipment_type)
        if contract is None:
            raise ValidationError(
                code="EQUIPMENT_NOT_INSERTION_CAPABLE",
                message=f"Equipment type {equipment_type!r} is not insertion-capable.",
                details={"equipment_type": equipment_type},
            )
        if contract.insertion_mode == "SHUNT_PRIMARY":
            raise ValidationError(
                code="SHUNT_INSTRUMENT_REQUIRES_ATTACHMENT",
                message=(
                    f"{equipment_type!r} primary terminals are shunt-connected; "
                    "they cannot be inserted in series into a Simple Wire. "
                    "Use the explicit voltage-transformer primary attachment workflow."
                ),
                details={
                    "equipment_type": equipment_type,
                    "insertion_mode": contract.insertion_mode,
                    "required_terminal_mapping": contract.terminal_mapping,
                },
            )
        if contract.insertion_mode not in {"SERIES", "SERIES_PRIMARY"}:
            raise ValidationError(
                code="UNSUPPORTED_INSERTION_MODE",
                message=f"Unsupported insertion mode {contract.insertion_mode!r}.",
                details={"equipment_type": equipment_type, "insertion_mode": contract.insertion_mode},
            )

        connection_id = str(payload["connection_id"]).strip()
        if not connection_id:
            raise ValidationError(
                code="INVALID_INSERTION_CONNECTION",
                message="Insertion requires a non-empty connection ID.",
                details={},
            )
        route_geometry = payload.get("route_geometry")
        if not isinstance(route_geometry, Mapping):
            raise ValidationError(
                code="INSERTION_ROUTE_GEOMETRY_MISSING",
                message="Insertion requires the exact realized SLD route geometry snapshot.",
                details={"connection_id": connection_id},
            )
        if (
            route_geometry.get("core_connection_id") != connection_id
            or not isinstance(route_geometry.get("presentation_id"), str)
            or not route_geometry.get("presentation_id", "").strip()
        ):
            raise ValidationError(
                code="INSERTION_ROUTE_GEOMETRY_IDENTITY_MISMATCH",
                message="Insertion route geometry does not identify the selected Core and SLD connection.",
                details={"connection_id": connection_id},
            )

        connection = network.get_simple_wire_connection(connection_id)
        endpoint_a = connection.endpoint_a
        endpoint_b = connection.endpoint_b

        # The SLD route snapshot is presentation state, but its endpoint
        # descriptors must still identify the exact Core endpoints being
        # split. A connection ID alone is not a freshness fence: a stale SLD
        # projection could otherwise split a newer relationship with the same
        # ID and leave the two layers disagreeing about endpoint ownership.
        source_descriptor = route_geometry.get("source_endpoint")
        target_descriptor = route_geometry.get("target_endpoint")
        if not (
            self._route_endpoint_matches_core(source_descriptor, endpoint_a)
            and self._route_endpoint_matches_core(target_descriptor, endpoint_b)
        ):
            raise ValidationError(
                code="INSERTION_ROUTE_ENDPOINT_STALE",
                message=(
                    "The selected SLD route endpoints no longer match the "
                    "canonical Simple Wire endpoints. Refresh the SLD and retry."
                ),
                details={
                    "connection_id": connection_id,
                    "source_endpoint": (
                        dict(source_descriptor) if isinstance(source_descriptor, Mapping) else None
                    ),
                    "target_endpoint": (
                        dict(target_descriptor) if isinstance(target_descriptor, Mapping) else None
                    ),
                    "core_endpoint_a": dict(endpoint_a.to_mapping()),
                    "core_endpoint_b": dict(endpoint_b.to_mapping()),
                },
            )

        # Reserve deterministic replacement identities before any equipment,
        # terminal, or topology mutation. A collision discovered after removing
        # the original relationship would unnecessarily depend on rollback to
        # recover the user's original connection.
        first_connection_id = f"{connection_id}-A"
        second_connection_id = f"{connection_id}-B"
        if first_connection_id == second_connection_id:
            raise ValidationError(
                code="INSERTION_CONNECTION_ID_COLLISION",
                message="Replacement connection IDs collide.",
                details={"connection_id": connection_id},
            )
        existing_connection_ids = tuple(
            candidate
            for candidate in (first_connection_id, second_connection_id)
            if network.connectivity.contains(candidate)
        )
        if existing_connection_ids:
            raise ValidationError(
                code="INSERTION_REPLACEMENT_CONNECTION_ID_EXISTS",
                message="One or more deterministic replacement connection IDs are already in use.",
                details={
                    "connection_id": connection_id,
                    "conflicting_connection_ids": existing_connection_ids,
                },
            )
        if endpoint_a == endpoint_b:
            raise ValidationError(
                code="INVALID_INSERTION_CONNECTION",
                message="The target Simple Wire must have two distinct endpoints.",
                details={"connection_id": connection_id},
            )

        requested_equipment_id = payload.get("equipment_id")
        existing_equipment = False
        equipment_id = (
            str(requested_equipment_id).strip()
            if requested_equipment_id is not None
            else f"insert-{command.command_id.hex}"
        )
        try:
            existing = network.get_by_identity(equipment_id)
        except KeyError:
            existing = None
        if existing is not None:
            # Existing-equipment insertion is the canonical SelectTool drag
            # path. Reuse the Core identity; never recreate the object merely
            # to make it fit the insertion workflow.
            expected_class = {
                "breaker": "Breaker",
                "disconnector": "Disconnector",
                "transformer": "Transformer",
                "line": "Line",
                "cable": "Cable",
                "current_transformer": "CurrentTransformer",
                "potential_transformer": "PT",
                "cvt": "CapacitiveVoltageTransformer",
            }[equipment_type]
            actual_type = str(
                getattr(getattr(existing, "equipment_type", None), "value", getattr(existing, "equipment_type", ""))
            ).strip().lower()
            class_name = type(existing).__name__.strip().lower()
            canonical_type = {"potential_transformer": "pt", "cvt": "cvt"}.get(
                equipment_type, equipment_type
            )
            if class_name != expected_class.lower() and actual_type not in {
                equipment_type, expected_class.lower(), canonical_type
            }:
                raise ValidationError(
                    code="EQUIPMENT_TYPE_MISMATCH",
                    message=f"Equipment {equipment_id!r} is not a {equipment_type}.",
                    details={"equipment_id": equipment_id, "equipment_type": equipment_type},
                )
            current_connections = tuple(network.connectivity.connections_for_equipment(equipment_id))
            if current_connections:
                raise ValidationError(
                    code="EQUIPMENT_ALREADY_CONNECTED",
                    message=(
                        f"Equipment {equipment_id!r} already participates in electrical topology "
                        "and cannot be inserted without creating conflicting connectivity."
                    ),
                    details={
                        "equipment_id": equipment_id,
                        "connection_ids": tuple(c.connection_id for c in current_connections),
                    },
                )
            terminal_roles = {str(getattr(t, "role", "")) for t in getattr(existing, "terminals", ())}
            missing_roles = tuple(role for role in contract.terminal_mapping if role not in terminal_roles)
            if missing_roles:
                raise ValidationError(
                    code="EQUIPMENT_TERMINALS_INCOMPATIBLE",
                    message=f"Existing {equipment_type} is missing required insertion terminals.",
                    details={"equipment_id": equipment_id, "missing_roles": missing_roles},
                )
            occupied = tuple(
                str(getattr(terminal, "role", ""))
                for terminal in getattr(existing, "terminals", ())
                if getattr(terminal, "endpoint", None) is not None
            )
            if occupied:
                raise ValidationError(
                    code="EQUIPMENT_TERMINAL_ALREADY_BOUND",
                    message=f"Equipment {equipment_id!r} has occupied electrical terminals.",
                    details={"equipment_id": equipment_id, "terminal_roles": occupied},
                )
            existing_equipment = True

        mapping = payload.get("terminal_mapping")
        terminal_mapping = (
            tuple(mapping)
            if mapping is not None
            else contract.terminal_mapping
        )
        if tuple(terminal_mapping) != contract.terminal_mapping:
            raise ValidationError(
                code="UNSUPPORTED_TERMINAL_MAPPING",
                message=(
                    f"{equipment_type!r} insertion requires terminal mapping "
                    f"{contract.terminal_mapping!r}."
                ),
                details={
                    "equipment_type": equipment_type,
                    "requested_mapping": tuple(terminal_mapping),
                    "required_mapping": contract.terminal_mapping,
                },
            )

        parameters = dict(payload.get("creation_parameters") or {})
        forbidden = {
            "endpoint", "endpoint_from", "endpoint_to", "endpoint_a", "endpoint_b",
            "p1_endpoint", "p2_endpoint", "s1_endpoint", "s2_endpoint",
            "primary_a", "primary_b", "secondary_a", "secondary_b",
            "h1_endpoint", "h2_endpoint", "x1_endpoint", "x2_endpoint",
            "command_id", "correlation_id", "causation_id",
        }
        if forbidden.intersection(parameters):
            raise ValidationError(
                code="INSERTION_ENDPOINT_OVERRIDE",
                message="Insertion creation parameters cannot override terminal endpoints.",
                details={
                    "equipment_type": equipment_type,
                    "equipment_id": equipment_id,
                    "fields": sorted(forbidden.intersection(parameters)),
                },
            )
        self._validate_creation_parameters(
            equipment_type=equipment_type,
            equipment_id=equipment_id,
            parameters=parameters,
        )

        # Validate all placement metadata before constructing child commands
        # or mutating Core state. These values are persisted in the result and
        # consumed by the projection layer, so malformed metadata must not
        # survive until after topology has changed.
        raw_position = payload.get("insertion_position")
        if not isinstance(raw_position, (tuple, list)) or len(raw_position) != 2:
            raise ValidationError(
                code="INVALID_INSERTION_POSITION",
                message="Insertion position must contain exactly two coordinates.",
                details={},
            )
        insertion_position_values: list[float] = []
        for coordinate in raw_position:
            if isinstance(coordinate, bool) or not isinstance(coordinate, (int, float)):
                raise ValidationError(
                    code="INVALID_INSERTION_POSITION",
                    message="Insertion coordinates must be finite numeric values.",
                    details={"insertion_position": raw_position},
                )
            numeric_coordinate = float(coordinate)
            if not math.isfinite(numeric_coordinate):
                raise ValidationError(
                    code="INVALID_INSERTION_POSITION",
                    message="Insertion coordinates must be finite numeric values.",
                    details={"insertion_position": raw_position},
                )
            insertion_position_values.append(numeric_coordinate)
        insertion_position = tuple(insertion_position_values)

        raw_orientation = payload.get("orientation")
        if isinstance(raw_orientation, bool) or not isinstance(raw_orientation, (int, float)):
            raise ValidationError(
                code="INVALID_INSERTION_ORIENTATION",
                message="Insertion orientation must be a finite numeric value.",
                details={"orientation": raw_orientation},
            )
        orientation = float(raw_orientation)
        if not math.isfinite(orientation):
            raise ValidationError(
                code="INVALID_INSERTION_ORIENTATION",
                message="Insertion orientation must be a finite numeric value.",
                details={"orientation": raw_orientation},
            )

        raw_terminal_anchors = payload.get("terminal_anchors")
        terminal_anchors: dict[str, tuple[float, float]] | None = None
        if raw_terminal_anchors is not None:
            if not isinstance(raw_terminal_anchors, Mapping):
                raise ValidationError(
                    code="INVALID_INSERTION_TERMINAL_ANCHORS",
                    message="Terminal anchors must be a mapping from terminal roles to coordinate pairs.",
                    details={},
                )
            terminal_anchors = {}
            for raw_role, raw_anchor in raw_terminal_anchors.items():
                if not isinstance(raw_role, str) or not raw_role.strip():
                    raise ValidationError(
                        code="INVALID_INSERTION_TERMINAL_ANCHORS",
                        message="Terminal anchor roles must be non-empty strings.",
                        details={},
                    )
                if not isinstance(raw_anchor, (tuple, list)) or len(raw_anchor) != 2:
                    raise ValidationError(
                        code="INVALID_INSERTION_TERMINAL_ANCHORS",
                        message="Each terminal anchor must contain exactly two coordinates.",
                        details={"terminal_role": raw_role},
                    )
                coordinates: list[float] = []
                for coordinate in raw_anchor:
                    if isinstance(coordinate, bool) or not isinstance(coordinate, (int, float)):
                        raise ValidationError(
                            code="INVALID_INSERTION_TERMINAL_ANCHORS",
                            message="Terminal anchor coordinates must be finite numeric values.",
                            details={"terminal_role": raw_role},
                        )
                    numeric_coordinate = float(coordinate)
                    if not math.isfinite(numeric_coordinate):
                        raise ValidationError(
                            code="INVALID_INSERTION_TERMINAL_ANCHORS",
                            message="Terminal anchor coordinates must be finite numeric values.",
                            details={"terminal_role": raw_role},
                        )
                    coordinates.append(numeric_coordinate)
                normalized_role = raw_role.strip()
                if normalized_role not in terminal_mapping:
                    raise ValidationError(
                        code="INVALID_INSERTION_TERMINAL_ANCHORS",
                        message="Terminal anchors may only be supplied for the two mapped insertion terminals.",
                        details={
                            "terminal_role": normalized_role,
                            "allowed_terminal_roles": tuple(terminal_mapping),
                        },
                    )
                if normalized_role in terminal_anchors:
                    raise ValidationError(
                        code="INVALID_INSERTION_TERMINAL_ANCHORS",
                        message="Terminal anchor roles must be unique after normalization.",
                        details={"terminal_role": normalized_role},
                    )
                terminal_anchors[normalized_role] = (coordinates[0], coordinates[1])

        raw_segment_index = payload.get("segment_index")
        if isinstance(raw_segment_index, bool) or not isinstance(raw_segment_index, int) or raw_segment_index < 0:
            raise ValidationError(
                code="INVALID_INSERTION_SEGMENT_INDEX",
                message="Insertion segment index must be a non-negative integer.",
                details={"segment_index": raw_segment_index},
            )
        segment_index = raw_segment_index

        # The first mapped terminal is connected to the first side of the
        # existing relationship; the second mapped terminal is connected to
        # the second side. The explicit mapping is the engineering contract,
        # not a UI terminal-name guess.
        input_role, output_role = terminal_mapping
        equipment_type_enum = self._core_equipment_type(equipment_type)
        input_ref = EndpointReference.terminal(
            equipment_type=equipment_type_enum,
            equipment_id=equipment_id,
            terminal_role=input_role,
        )
        output_ref = EndpointReference.terminal(
            equipment_type=equipment_type_enum,
            equipment_id=equipment_id,
            terminal_role=output_role,
        )

        # New-equipment insertion still uses the canonical creation command.
        # Existing-equipment insertion deliberately skips creation and reuses
        # the already registered Core object.
        if not existing_equipment:
            create_command = self._creation_command(
                equipment_type=equipment_type,
                equipment_id=equipment_id,
                parameters=parameters,
                command=command,
            )
            create_result = self._command_executor(create_command, transaction)
            if not create_result.success:
                raise ValidationError(
                    code="EQUIPMENT_CREATION_FAILED",
                    message=create_result.message or "Equipment creation failed.",
                    details=dict(create_result.metadata),
                )

        # Synchronize the inserted Core terminals through the canonical
        # Application connection path. Simple Wire relationships intentionally
        # remain separate topology records; the terminal endpoint is owned by
        # Terminal and is therefore established by CONNECT_TERMINAL rather than
        # by mutating Terminal directly here.
        for role, target_ref in ((input_role, endpoint_a), (output_role, endpoint_b)):
            connect_result = self._command_executor(
                ConnectTerminalCommand(
                    terminal=(input_ref if role == input_role else output_ref),
                    target=target_ref,
                    correlation_id=command.correlation_id,
                    causation_id=command.command_id,
                ),
                transaction,
            )
            if not connect_result.success:
                raise ValidationError(
                    code="INSERTION_TERMINAL_CONNECTION_FAILED",
                    message=connect_result.message or f"Terminal {role!r} connection failed.",
                    details={
                        "equipment_id": equipment_id,
                        "terminal_role": role,
                        "target": dict(target_ref.to_mapping()),
                        "metadata": dict(connect_result.metadata),
                    },
                )

        # The canonical connection service above is deliberately the only
        # terminal mutation path. Verify the resulting local Terminal state
        # before replacing the relationship so a stale/contradictory Core
        # state can never be hidden by the new Simple Wires.
        inserted_equipment = network.get_by_identity(equipment_id)
        terminals_by_role = {
            str(getattr(terminal, "role", "")): terminal
            for terminal in getattr(inserted_equipment, "terminals", ())
        }
        for role, target_ref in ((input_role, endpoint_a), (output_role, endpoint_b)):
            terminal = terminals_by_role.get(role)
            if terminal is None or getattr(terminal, "endpoint", None) is None:
                raise ValidationError(
                    code="INSERTION_TERMINAL_STATE_INVALID",
                    message=f"Required insertion terminal {role!r} is not connected.",
                    details={"equipment_id": equipment_id, "terminal_role": role},
                )
            # CONNECT_TERMINAL resolves the target through the canonical
            # Application endpoint resolver. Re-resolve it here and compare
            # object identity so Terminal.endpoint and the topology endpoint
            # cannot silently diverge before the Simple Wires are committed.
            expected_endpoint = EndpointResolver.resolve(context, target_ref)
            if terminal.endpoint is not expected_endpoint:
                raise ValidationError(
                    code="INSERTION_TERMINAL_TOPOLOGY_MISMATCH",
                    message=f"Insertion terminal {role!r} does not reference the canonical topology endpoint.",
                    details={
                        "equipment_id": equipment_id,
                        "terminal_role": role,
                        "target": dict(target_ref.to_mapping()),
                    },
                )

        # CT secondary terminals are intentionally outside the insertion
        # contract. They must retain exactly the state produced before the
        # insertion transaction (normally disconnected) and are never touched
        # by the primary-path connection commands above.
        secondary_roles = {
            "current_transformer": ("S1", "S2"),
            "potential_transformer": ("secondary_a", "secondary_b"),
            "cvt": ("X1", "X2"),
        }.get(equipment_type, ())
        for role in secondary_roles:
            terminal = terminals_by_role.get(role)
            if terminal is None:
                raise ValidationError(
                    code="INSERTION_INSTRUMENT_SECONDARY_MISSING",
                    message=f"{equipment_type} is missing required secondary terminal {role!r}.",
                    details={"equipment_id": equipment_id, "terminal_role": role},
                )
            if getattr(terminal, "endpoint", None) is not None:
                raise ValidationError(
                    code="INSERTION_INSTRUMENT_SECONDARY_CONNECTED",
                    message=(
                        f"{equipment_type} secondary terminal {role!r} must remain "
                        "unconnected during primary-path insertion."
                    ),
                    details={"equipment_id": equipment_id, "terminal_role": role},
                )

        # Remove the original relationship only after both inserted terminals
        # have been established through the canonical Application path.
        remove_result = self._command_executor(
            RemoveSimpleWireConnectionCommand(
                connection_id=connection_id,
                endpoint_a=endpoint_a,
                endpoint_b=endpoint_b,
                correlation_id=command.correlation_id,
                causation_id=command.command_id,
            ),
            transaction,
        )
        if not remove_result.success:
            raise ValidationError(
                code="INSERTION_ORIGINAL_CONNECTION_REMOVE_FAILED",
                message=remove_result.message or "Original connection removal failed.",
                details=dict(remove_result.metadata),
            )

        first_result = self._command_executor(
            CreateSimpleWireConnectionCommand(
                connection_id=first_connection_id,
                endpoint_a=endpoint_a,
                endpoint_b=input_ref,
                correlation_id=command.correlation_id,
                causation_id=command.command_id,
            ),
            transaction,
        )
        if not first_result.success:
            raise ValidationError(
                code="INSERTION_FIRST_CONNECTION_FAILED",
                message=first_result.message or "First replacement connection failed.",
                details=dict(first_result.metadata),
            )

        second_result = self._command_executor(
            CreateSimpleWireConnectionCommand(
                connection_id=second_connection_id,
                endpoint_a=output_ref,
                endpoint_b=endpoint_b,
                correlation_id=command.correlation_id,
                causation_id=command.command_id,
            ),
            transaction,
        )
        if not second_result.success:
            raise ValidationError(
                code="INSERTION_SECOND_CONNECTION_FAILED",
                message=second_result.message or "Second replacement connection failed.",
                details=dict(second_result.metadata),
            )

        # Validate the authoritative aggregate before the outer transaction can
        # commit. The original direct relationship must be gone.
        if network.connectivity.contains(connection_id):
            raise ValidationError(
                code="INSERTION_DIRECT_CONNECTION_REMAINS",
                message="The original Simple Wire remains after insertion.",
                details={"connection_id": connection_id},
            )
        if not network.connectivity.contains(first_connection_id) or not network.connectivity.contains(second_connection_id):
            raise ValidationError(
                code="INSERTION_REPLACEMENT_CONNECTION_MISSING",
                message="Insertion did not produce both replacement Simple Wires.",
                details={
                    "first_connection_id": first_connection_id,
                    "second_connection_id": second_connection_id,
                },
            )

        try:
            network.connectivity.validate(network)
            network.validate()
        except Exception as exc:
            raise ValidationError(
                code="INSERTION_TOPOLOGY_INVALID",
                message=f"Inserted topology failed Core validation: {exc}",
                details={"connection_id": connection_id, "equipment_id": equipment_id},
            ) from exc

        return ApplicationResult.success_result(
            value=(None if existing_equipment else create_result.value),
            message=f"{equipment_type.title()} {equipment_id} inserted into {connection_id}.",
            metadata={
                "insertion": True,
                "connection_id": connection_id,
                "equipment_type": equipment_type,
                "equipment_id": equipment_id,
                "existing_equipment": existing_equipment,
                "insertion_position": insertion_position,
                "orientation": orientation,
                "segment_index": segment_index,
                "terminal_anchors": (
                    None if terminal_anchors is None else dict(terminal_anchors)
                ),
                "route_geometry": route_geometry,
                "terminal_mapping": tuple(terminal_mapping),
                "endpoint_a": dict(endpoint_a.to_mapping()),
                "endpoint_b": dict(endpoint_b.to_mapping()),
                "input_endpoint": dict(input_ref.to_mapping()),
                "output_endpoint": dict(output_ref.to_mapping()),
                "replacement_connection_ids": (first_connection_id, second_connection_id),
                "sld_node_id": f"sld-core-{equipment_id}",
                "sld_connection_ids": (
                    f"sld-wire-{first_connection_id}",
                    f"sld-wire-{second_connection_id}",
                ),
            },
        )

    def attach_shunt_instrument(
        self,
        command: Command,
        context: Any,
        transaction: Transaction,
    ) -> ApplicationResult[Any]:
        """Create a PT/CVT and connect its primary winding across two endpoints.

        This path intentionally does not accept a Simple Wire ID and cannot
        remove, split, or replace an existing feeder relationship.
        """
        from ..commands.insertion_commands import ATTACH_SHUNT_INSTRUMENT
        if command.command_type != ATTACH_SHUNT_INSTRUMENT:
            raise TypeError("command must be an AttachShuntInstrumentCommand.")
        payload = command.payload
        equipment_type = str(payload["equipment_type"]).strip().lower()
        if equipment_type not in {"potential_transformer", "cvt"}:
            raise ValidationError(
                code="UNSUPPORTED_SHUNT_INSTRUMENT",
                message="Only PT and CVT primary shunt attachment is supported.",
                details={"equipment_type": equipment_type},
            )
        endpoint_a = payload.get("endpoint_a")
        endpoint_b = payload.get("endpoint_b")
        if not isinstance(endpoint_a, EndpointReference) or not isinstance(endpoint_b, EndpointReference):
            raise ValidationError(
                code="INVALID_SHUNT_PRIMARY_ENDPOINTS",
                message="Both primary endpoints must be canonical EndpointReference values.",
                details={},
            )
        if endpoint_a == endpoint_b:
            raise ValidationError(
                code="DUPLICATE_SHUNT_PRIMARY_ENDPOINT",
                message="PT/CVT primary terminals must connect to two distinct endpoints.",
                details={},
            )

        network = getattr(context, "network", None)
        if network is None:
            raise RuntimeError("Shunt attachment requires the canonical Network.")
        equipment_id = str(payload["equipment_id"]).strip()
        try:
            existing = network.get_by_identity(equipment_id)
        except KeyError:
            existing = None
        if existing is not None:
            raise ValidationError(
                code="SHUNT_INSTRUMENT_ALREADY_EXISTS",
                message=f"Equipment identity {equipment_id!r} is already in use.",
                details={"equipment_id": equipment_id},
            )

        # Resolve both endpoints before creating equipment so stale or foreign
        # references fail before the transaction performs any mutation.
        EndpointResolver.resolve(context, endpoint_a)
        EndpointResolver.resolve(context, endpoint_b)

        parameters = dict(payload.get("creation_parameters") or {})
        forbidden = {
            "primary_a", "primary_b", "h1_endpoint", "h2_endpoint",
            "secondary_a", "secondary_b", "x1_endpoint", "x2_endpoint",
            "command_id", "correlation_id", "causation_id",
        }
        overridden = sorted(forbidden.intersection(parameters))
        if overridden:
            raise ValidationError(
                code="SHUNT_ENDPOINT_OVERRIDE",
                message="Creation parameters cannot override canonical shunt endpoints.",
                details={"fields": tuple(overridden)},
            )
        self._validate_creation_parameters(
            equipment_type=equipment_type,
            equipment_id=equipment_id,
            parameters=parameters,
        )

        position = payload.get("presentation_position")
        if (
            not isinstance(position, (tuple, list))
            or len(position) != 2
            or any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) for value in position)
        ):
            raise ValidationError(
                code="INVALID_SHUNT_PRESENTATION_POSITION",
                message="Presentation position must contain two finite numeric coordinates.",
                details={},
            )
        parameters["presentation_x"] = float(position[0])
        parameters["presentation_y"] = float(position[1])

        if equipment_type == "potential_transformer":
            primary_roles = ("primary_a", "primary_b")
            terminal_type = EquipmentType.PT
        else:
            primary_roles = ("H1", "H2")
            terminal_type = EquipmentType.CVT
        # Create the instrument with disconnected terminals. The following
        # canonical ConnectTerminalCommand calls are the sole topology mutation
        # path for this operation, avoiding double-binding in model creation.
        creation_parameters = parameters

        create_command = self._creation_command(
            equipment_type=equipment_type,
            equipment_id=equipment_id,
            parameters=creation_parameters,
            command=command,
        )
        create_result = self._command_executor(create_command, transaction)
        if not create_result.success:
            raise ValidationError(
                code="SHUNT_INSTRUMENT_CREATION_FAILED",
                message=create_result.message or "PT/CVT creation failed.",
                details=dict(create_result.metadata),
            )

        for role, target in zip(primary_roles, (endpoint_a, endpoint_b)):
            terminal_ref = EndpointReference.terminal(
                equipment_type=terminal_type,
                equipment_id=equipment_id,
                terminal_role=role,
            )
            result = self._command_executor(
                ConnectTerminalCommand(
                    terminal=terminal_ref,
                    target=target,
                    correlation_id=command.correlation_id,
                    causation_id=command.command_id,
                ),
                transaction,
            )
            if not result.success:
                raise ValidationError(
                    code="SHUNT_PRIMARY_CONNECTION_FAILED",
                    message=result.message or f"Primary terminal {role!r} could not be connected.",
                    details={
                        "equipment_id": equipment_id,
                        "terminal_role": role,
                        "target": dict(target.to_mapping()),
                        "metadata": dict(result.metadata),
                    },
                )

        instrument = network.get_by_identity(equipment_id)
        terminals = {str(getattr(item, "role", "")): item for item in getattr(instrument, "terminals", ())}
        for role, target in zip(primary_roles, (endpoint_a, endpoint_b)):
            terminal = terminals.get(role)
            if terminal is None or getattr(terminal, "endpoint", None) is not EndpointResolver.resolve(context, target):
                raise ValidationError(
                    code="SHUNT_PRIMARY_STATE_MISMATCH",
                    message=f"PT/CVT primary terminal {role!r} does not match its selected Core endpoint.",
                    details={"equipment_id": equipment_id, "terminal_role": role},
                )

        secondary_roles = ("secondary_a", "secondary_b") if equipment_type == "potential_transformer" else ("X1", "X2")
        for role in secondary_roles:
            terminal = terminals.get(role)
            if terminal is None or getattr(terminal, "endpoint", None) is not None:
                raise ValidationError(
                    code="SHUNT_SECONDARY_MUST_REMAIN_ISOLATED",
                    message=f"Secondary terminal {role!r} must remain unconnected during primary attachment.",
                    details={"equipment_id": equipment_id, "terminal_role": role},
                )

        try:
            network.connectivity.validate(network)
            network.validate()
        except Exception as exc:
            raise ValidationError(
                code="SHUNT_ATTACHMENT_TOPOLOGY_INVALID",
                message=f"PT/CVT shunt attachment failed Core topology validation: {exc}",
                details={"equipment_id": equipment_id},
            ) from exc

        return ApplicationResult.success_result(
            value=create_result.value,
            message=f"{equipment_type.upper()} {equipment_id} attached across the selected primary endpoints.",
            metadata={
                "shunt_attachment": True,
                "equipment_type": equipment_type,
                "equipment_id": equipment_id,
                "primary_terminal_roles": primary_roles,
                "primary_endpoint_a": dict(endpoint_a.to_mapping()),
                "primary_endpoint_b": dict(endpoint_b.to_mapping()),
                "secondary_terminal_roles": secondary_roles,
                "secondary_terminals_connected": False,
                "presentation_position": (float(position[0]), float(position[1])),
                "feeder_connections_modified": False,
            },
        )

    @staticmethod
    def _validate_creation_parameters(
        *,
        equipment_type: str,
        equipment_id: str,
        parameters: Mapping[str, Any],
    ) -> None:
        """Validate insertion engineering data before child-command construction."""
        allowed = _CREATION_ALLOWED_FIELDS[equipment_type]
        invalid_fields = sorted(set(parameters) - allowed)
        missing_fields = tuple(
            field
            for field in _CREATION_REQUIRED_FIELDS[equipment_type]
            if field not in parameters or parameters[field] is None
        )
        invalid_values: dict[str, str] = {}

        numeric_fields = {
            "voltage_kv", "rated_current_a", "operating_time", "presentation_x",
            "presentation_y", "r", "x", "b", "resistance_ohm", "reactance_ohm",
            "shunt_susceptance_siemens", "rated_voltage_kv", "rated_current_a",
            "zero_sequence_resistance_ohm",
            "zero_sequence_reactance_ohm", "length_km", "r1_ohm_per_km",
            "x1_ohm_per_km", "b1_us_per_km", "r0_ohm_per_km",
            "x0_ohm_per_km", "b0_us_per_km", "thermal_limit_mva", "rated_voltage_kv", "rated_current_a", "impedance_base_mva",
            "impedance_base_voltage_kv", "tap", "shift", "rate_mva",
            "primary_rated_current_a", "secondary_rated_current_a", "burden_va",
            "primary_voltage_kv", "secondary_voltage_v", "rated_primary_voltage_kv",
            "rated_secondary_voltage_v", "rated_burden_va", "phase_displacement_deg",
            "frequency_hz", "current_a", "interrupting_ka",
        }
        positive_fields = {
            "voltage_kv", "rated_current_a", "operating_time", "length_km",
            "impedance_base_mva",
            "impedance_base_voltage_kv", "tap", "rate_mva",
            "primary_rated_current_a", "secondary_rated_current_a", "burden_va",
            "primary_voltage_kv", "secondary_voltage_v", "rated_primary_voltage_kv",
            "rated_secondary_voltage_v", "frequency_hz",
        }
        for field in numeric_fields.intersection(parameters):
            value = parameters[field]
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                invalid_values[field] = "must be numeric"
                continue
            numeric = float(value)
            if not math.isfinite(numeric):
                invalid_values[field] = "must be finite"
            elif field in positive_fields and numeric <= 0.0:
                invalid_values[field] = "must be greater than zero"

        if equipment_type == "cable" and "conductor_count" in parameters:
            conductor_count = parameters["conductor_count"]
            if (
                isinstance(conductor_count, bool)
                or not isinstance(conductor_count, int)
                or conductor_count < 1
            ):
                invalid_values["conductor_count"] = "must be a positive integer"

        if equipment_type == "cable" and "in_service" in parameters:
            if not isinstance(parameters["in_service"], bool):
                invalid_values["in_service"] = "must be boolean"

        if equipment_type == "transformer":
            basis = parameters.get("impedance_basis")
            if basis is None:
                if "impedance_basis" not in missing_fields:
                    missing_fields = (*missing_fields, "impedance_basis")
            else:
                normalized_basis = (
                    basis.value if hasattr(basis, "value") else str(basis).strip().lower()
                )
                if normalized_basis not in {"pu", "engineering"}:
                    invalid_values["impedance_basis"] = "must be 'pu' or 'engineering'"

            if parameters.get("impedance_base_mva") is None and parameters.get("rate_mva") is None:
                missing_fields = (*missing_fields, "impedance_base_mva_or_rate_mva")

        if invalid_fields or missing_fields or invalid_values:
            details = {
                "equipment_type": equipment_type,
                "equipment_id": equipment_id,
                "missing_fields": tuple(dict.fromkeys(missing_fields)),
                "invalid_fields": tuple(invalid_fields),
            }
            if invalid_values:
                details["invalid_values"] = dict(invalid_values)
            raise ValidationError(
                code="INVALID_INSERTION_CREATION_PARAMETERS",
                message=f"Invalid engineering parameters for {equipment_type!r} insertion.",
                details=details,
            )

    @staticmethod
    def _creation_command(
        *,
        equipment_type: str,
        equipment_id: str,
        parameters: Mapping[str, Any],
        command: Command,
    ) -> Command:
        common = dict(
            parameters,
            command_id=None,
            correlation_id=command.correlation_id,
            causation_id=command.command_id,
        )
        if equipment_type == "breaker":
            return CreateBreakerCommand(
                breaker_id=equipment_id,
                **common,
            )
        if equipment_type == "disconnector":
            return CreateDisconnectorCommand(
                disconnector_id=equipment_id,
                **common,
            )
        if equipment_type == "line":
            return CreateLineCommand(line_id=equipment_id, **common)
        if equipment_type == "cable":
            return CreateCableCommand(cable_id=equipment_id, **common)
        if equipment_type == "transformer":
            return CreateTransformerCommand(
                transformer_id=equipment_id,
                **common,
            )
        if equipment_type == "current_transformer":
            return CreateCurrentTransformerCommand(
                transformer_id=equipment_id,
                **common,
            )
        if equipment_type == "potential_transformer":
            return CreatePTCommand(
                pt_id=equipment_id,
                **common,
            )
        if equipment_type == "cvt":
            return CreateCapacitiveVoltageTransformerCommand(
                transformer_id=equipment_id,
                **common,
            )
        raise ValueError(f"Unsupported insertion-capable equipment type: {equipment_type!r}")


class ElectricalInsertionCommandHandlers:
    """Register the insertion command in the single Application registry."""

    def __init__(self, service: ElectricalInsertionService) -> None:
        if not isinstance(service, ElectricalInsertionService):
            raise TypeError("service must be an ElectricalInsertionService.")
        self._service = service

    def handlers(self) -> dict[str, Any]:
        from ..commands.insertion_commands import (
            INSERT_EQUIPMENT_INTO_CONNECTION,
            ATTACH_SHUNT_INSTRUMENT,
        )
        return {
            INSERT_EQUIPMENT_INTO_CONNECTION: self.execute,
            ATTACH_SHUNT_INSTRUMENT: self.attach_shunt_instrument,
        }

    def execute(self, command: Command, context: Any, transaction: Transaction) -> ApplicationResult:
        return self._service.execute(command, context, transaction)

    def attach_shunt_instrument(self, command: Command, context: Any, transaction: Transaction) -> ApplicationResult:
        return self._service.attach_shunt_instrument(command, context, transaction)


__all__ = [
    "ElectricalInsertionService",
    "ElectricalInsertionCommandHandlers",
]
