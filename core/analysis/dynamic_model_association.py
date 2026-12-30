# ============================================================
# File: core/analysis/dynamic_model_association.py
# GridForge V2 — Dynamic Machine Model Association
# Author: Subhendu Mishra
# ============================================================
"""Persistent application-level association of synchronous machines to dynamic models."""

from __future__ import annotations

from dataclasses import dataclass
import math
from types import MappingProxyType
from typing import Any, Mapping

from core.solver.dynamics.machine_models import ClassicalMachineParameters


def _freeze_metadata_value(value: Any) -> Any:
    """Recursively freeze built-in metadata containers without coercing typed objects."""
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze_metadata_value(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_metadata_value(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(_freeze_metadata_value(item) for item in value)
    return value


def _freeze_dynamic_component_configuration(value: Any, path: str = "configuration") -> Any:
    """Accept only deterministic JSON-compatible configuration values."""
    if isinstance(value, Mapping):
        normalized = {}
        for key, item in value.items():
            if not isinstance(key, str) or not key.strip():
                raise ValueError(f"{path} keys must be non-empty strings.")
            normalized[key] = _freeze_dynamic_component_configuration(item, f"{path}.{key}")
        return MappingProxyType(normalized)
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_dynamic_component_configuration(item, f"{path}[{index}]") for index, item in enumerate(value))
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{path} numeric values must be finite.")
        return value
    raise TypeError(f"{path} contains unsupported non-JSON configuration value {type(value).__name__}.")


@dataclass(frozen=True, slots=True)
class DynamicMachineModelAssociation:
    """Immutable project-owned dynamic model binding for one machine identity."""

    machine_id: str
    bus_id: str
    model_type: str
    parameters: ClassicalMachineParameters
    connection_path: tuple[str, ...] = ()
    mechanical_power: float = 0.0
    disconnected_rotor_policy: str = "continue_with_zero_electrical_power"
    metadata: Mapping[str, Any] = MappingProxyType({})
    project_id: str = ""
    activation_generation: int = 0
    machine_base_mva: float | None = None
    mechanical_power_basis: str | None = None
    conductor_roles: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.machine_id, str) or not self.machine_id.strip():
            raise ValueError("machine_id must be a non-empty string.")
        if not isinstance(self.bus_id, str) or not self.bus_id.strip():
            raise ValueError("bus_id must be a non-empty string.")
        if not isinstance(self.model_type, str) or not self.model_type.strip():
            raise ValueError("model_type must be a non-empty string.")
        if not isinstance(self.parameters, ClassicalMachineParameters):
            raise TypeError("parameters must be ClassicalMachineParameters.")
        if not isinstance(self.project_id, str) or not self.project_id.strip():
            raise ValueError("project_id must be a non-empty string.")
        if not isinstance(self.activation_generation, int) or isinstance(self.activation_generation, bool) or self.activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        object.__setattr__(self, "project_id", self.project_id.strip())
        object.__setattr__(self, "machine_id", self.machine_id.strip())
        object.__setattr__(self, "bus_id", self.bus_id.strip())
        object.__setattr__(self, "model_type", self.model_type.strip())
        if isinstance(self.connection_path, (str, bytes)):
            raise TypeError("connection_path must be an ordered sequence of switching-equipment IDs.")
        raw_path = tuple(self.connection_path)
        if any(not isinstance(item, str) for item in raw_path):
            raise TypeError("connection_path entries must be canonical string equipment IDs.")
        path = tuple(item.strip() for item in raw_path)
        if any(not item for item in path):
            raise ValueError(
                f"Dynamic machine '{self.machine_id}' connection_path contains an empty equipment ID."
            )
        if len(path) != len(set(path)):
            raise ValueError(
                f"Dynamic machine '{self.machine_id}' connection_path contains duplicate equipment IDs."
            )
        object.__setattr__(self, "connection_path", path)
        policy = str(self.disconnected_rotor_policy).strip()
        if policy != "continue_with_zero_electrical_power":
            raise ValueError(
                f"Dynamic machine '{self.machine_id}' has unsupported disconnected_rotor_policy "
                f"{policy!r}; the supported policy is 'continue_with_zero_electrical_power'."
            )
        object.__setattr__(self, "disconnected_rotor_policy", policy)
        object.__setattr__(self, "mechanical_power", float(self.mechanical_power))
        power_basis = self.mechanical_power_basis
        if power_basis is not None and power_basis != "machine_per_unit":
            raise ValueError("mechanical_power_basis must be explicitly declared as machine_per_unit when supplied.")
        object.__setattr__(self, "mechanical_power_basis", power_basis)
        machine_base = self.machine_base_mva
        if machine_base is not None:
            if isinstance(machine_base, bool):
                raise TypeError("machine_base_mva must be numeric or None.")
            machine_base = float(machine_base)
            if not math.isfinite(machine_base) or machine_base <= 0.0:
                raise ValueError("machine_base_mva must be positive and finite when supplied.")
        object.__setattr__(self, "machine_base_mva", machine_base)
        if isinstance(self.conductor_roles, (str, bytes)):
            raise TypeError("conductor_roles must be an ordered collection, not a string.")
        roles = tuple(self.conductor_roles)
        if any(not isinstance(role, str) or not role.strip() for role in roles):
            raise ValueError("conductor_roles must contain non-empty physical conductor role strings.")
        roles = tuple(role.strip().upper() for role in roles)
        allowed_roles = {"A", "B", "C", "N", "PE", "SHIELD", "PILOT", "OTHER"}
        if any(role not in allowed_roles for role in roles):
            raise ValueError("conductor_roles contains an unsupported physical conductor role.")
        if len(roles) != len(set(roles)):
            raise ValueError("conductor_roles cannot contain duplicate physical conductor roles.")
        object.__setattr__(self, "conductor_roles", roles)
        object.__setattr__(self, "metadata", _freeze_metadata_value(self.metadata))

    def to_dict(self) -> dict[str, Any]:
        p = self.parameters
        return {
            "project_id": self.project_id,
            "activation_generation": self.activation_generation,
            "machine_id": self.machine_id,
            "bus_id": self.bus_id,
            "connection_path": list(self.connection_path),
            "disconnected_rotor_policy": self.disconnected_rotor_policy,
            "model_type": self.model_type,
            "mechanical_power": self.mechanical_power,
            "machine_base_mva": self.machine_base_mva,
            "mechanical_power_basis": self.mechanical_power_basis,
            "conductor_roles": list(self.conductor_roles),
            "parameters": {"H": p.H, "Xd_prime": p.Xd_prime, "D": p.D, "Efd": p.Efd,
                           "initial_delta": p.initial_delta, "initial_omega": p.initial_omega},
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, project_id: str | None = None, activation_generation: int | None = None) -> "DynamicMachineModelAssociation":
        if not isinstance(data, Mapping):
            raise TypeError("Dynamic machine model association must be a mapping.")
        parameters = data.get("parameters")
        if not isinstance(parameters, Mapping):
            raise ValueError("Dynamic machine model parameters are required.")
        return cls(
            project_id=str(project_id if project_id is not None else data.get("project_id", "")),
            activation_generation=int(activation_generation if activation_generation is not None else data.get("activation_generation", 0)),
            machine_id=str(data.get("machine_id", "")),
            bus_id=str(data.get("bus_id", "")),
            connection_path=data.get("connection_path", ()),
            disconnected_rotor_policy=str(data.get("disconnected_rotor_policy", "continue_with_zero_electrical_power")),
            model_type=str(data.get("model_type", "")),
            mechanical_power=float(data.get("mechanical_power", 0.0)),
            machine_base_mva=data.get("machine_base_mva"),
            mechanical_power_basis=data.get("mechanical_power_basis"),
            conductor_roles=data.get("conductor_roles", ()),
            parameters=ClassicalMachineParameters(
                H=float(parameters["H"]), Xd_prime=float(parameters["Xd_prime"]),
                D=float(parameters.get("D", 0.0)), Efd=float(parameters.get("Efd", 1.0)),
                initial_delta=float(parameters.get("initial_delta", 0.0)),
                initial_omega=float(parameters.get("initial_omega", 0.0)),
            ),
            metadata=data.get("metadata", {}),
        )


@dataclass(frozen=True, slots=True)
class DynamicComponentModelAssociation:
    """Persistable project-owned identity/configuration for one generic dynamic component.

    This record intentionally does not instantiate solver physics. A registered
    solver factory must later resolve the exact model_id/model_version pair and
    validate the model-specific configuration before execution.
    """

    component_id: str
    equipment_id: str
    model_id: str
    model_version: str
    configuration: Mapping[str, Any]
    project_id: str
    activation_generation: int

    def __post_init__(self) -> None:
        for field in ("component_id", "equipment_id", "model_id", "model_version", "project_id"):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field} must be a non-empty string.")
            object.__setattr__(self, field, value.strip())
        if isinstance(self.activation_generation, bool) or not isinstance(self.activation_generation, int) or self.activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        if not isinstance(self.configuration, Mapping):
            raise TypeError("Dynamic component configuration must be a mapping.")
        object.__setattr__(self, "configuration", _freeze_dynamic_component_configuration(self.configuration))

    @property
    def identity(self):
        from core.solver.dynamics.component_contract import DynamicComponentIdentity
        return DynamicComponentIdentity(
            component_id=self.component_id,
            model_id=self.model_id,
            model_version=self.model_version,
        )

    def to_dict(self) -> dict[str, Any]:
        def thaw(value: Any) -> Any:
            if isinstance(value, Mapping):
                return {key: thaw(item) for key, item in value.items()}
            if isinstance(value, tuple):
                return [thaw(item) for item in value]
            return value
        return {
            "component_id": self.component_id,
            "equipment_id": self.equipment_id,
            "model_id": self.model_id,
            "model_version": self.model_version,
            "configuration": thaw(self.configuration),
            "project_id": self.project_id,
            "activation_generation": self.activation_generation,
        }

    @classmethod
    def from_dict(
        cls,
        data: Mapping[str, Any],
        *,
        project_id: str | None = None,
        activation_generation: int | None = None,
    ) -> "DynamicComponentModelAssociation":
        if not isinstance(data, Mapping):
            raise TypeError("Dynamic component model association must be a mapping.")
        configuration = data.get("configuration", {})
        if not isinstance(configuration, Mapping):
            raise ValueError("Dynamic component model configuration must be a mapping.")
        return cls(
            component_id=str(data.get("component_id", "")),
            equipment_id=str(data.get("equipment_id", "")),
            model_id=str(data.get("model_id", "")),
            model_version=str(data.get("model_version", "")),
            configuration=configuration,
            project_id=str(project_id if project_id is not None else data.get("project_id", "")),
            activation_generation=int(
                activation_generation if activation_generation is not None
                else data.get("activation_generation", 0)
            ),
        )


class DynamicComponentModelRegistry:
    """Project/activation-scoped registry of persisted generic component models."""

    def __init__(self, associations: tuple[DynamicComponentModelAssociation, ...] = ()) -> None:
        self._associations: dict[str, DynamicComponentModelAssociation] = {}
        self.replace(tuple(associations))

    def replace(self, associations: tuple[DynamicComponentModelAssociation, ...]) -> None:
        values = tuple(associations)
        if any(not isinstance(item, DynamicComponentModelAssociation) for item in values):
            raise TypeError("associations contains an invalid dynamic component model association.")
        scopes = {(item.project_id, item.activation_generation) for item in values}
        if len(scopes) > 1:
            raise ValueError("Dynamic component associations cannot mix project IDs or activation generations.")
        identities = tuple(item.component_id for item in values)
        if len(identities) != len(set(identities)):
            raise ValueError("Dynamic component association identities must be unique.")
        equipment_pairs = tuple((item.equipment_id, item.component_id) for item in values)
        if len(equipment_pairs) != len(set(equipment_pairs)):
            raise ValueError("Dynamic component equipment/component associations must be unique.")
        self._associations = {item.component_id: item for item in values}

    def bind(self, association: DynamicComponentModelAssociation) -> None:
        if not isinstance(association, DynamicComponentModelAssociation):
            raise TypeError("association must be DynamicComponentModelAssociation.")
        if self._associations:
            current = next(iter(self._associations.values()))
            if (association.project_id, association.activation_generation) != (
                current.project_id, current.activation_generation
            ):
                raise ValueError("Dynamic component association scope does not match the active registry.")
        if association.component_id in self._associations:
            raise ValueError(f"Dynamic component '{association.component_id}' is already registered.")
        self._associations[association.component_id] = association

    def get(self, component_id: str) -> DynamicComponentModelAssociation | None:
        return self._associations.get(str(component_id))

    def all(self) -> tuple[DynamicComponentModelAssociation, ...]:
        return tuple(self._associations[key] for key in sorted(self._associations))

    def snapshot(self) -> tuple[DynamicComponentModelAssociation, ...]:
        return self.all()

    @property
    def project_id(self) -> str | None:
        values = self.all()
        return values[0].project_id if values else None

    @property
    def activation_generation(self) -> int | None:
        values = self.all()
        return values[0].activation_generation if values else None


class DynamicMachineModelRegistry:
    """Project-scoped binding store; never part of Network topology."""

    def __init__(self, associations: tuple[DynamicMachineModelAssociation, ...] = ()) -> None:
        self._associations: dict[str, DynamicMachineModelAssociation] = {}
        self.replace(tuple(associations))

    @property
    def project_id(self) -> str | None:
        values = self.all()
        return values[0].project_id if values else None

    @property
    def activation_generation(self) -> int | None:
        values = self.all()
        return values[0].activation_generation if values else None

    def bind(self, association: DynamicMachineModelAssociation) -> None:
        if not isinstance(association, DynamicMachineModelAssociation):
            raise TypeError("association must be DynamicMachineModelAssociation.")
        if self._associations:
            current = next(iter(self._associations.values()))
            if association.project_id != current.project_id or association.activation_generation != current.activation_generation:
                raise ValueError(
                    "Dynamic model association scope does not match the active registry "
                    f"({current.project_id!r}, {current.activation_generation})."
                )
        self._associations[association.machine_id] = association

    def snapshot(self) -> tuple[DynamicMachineModelAssociation, ...]:
        return self.all()

    def replace(self, associations: tuple[DynamicMachineModelAssociation, ...]) -> None:
        values = tuple(associations)
        if any(not isinstance(item, DynamicMachineModelAssociation) for item in values):
            raise TypeError("associations contains an invalid dynamic model association.")
        scopes = {(item.project_id, item.activation_generation) for item in values}
        if len(scopes) > 1:
            raise ValueError("Dynamic model associations cannot mix project IDs or activation generations.")
        self._associations = {item.machine_id: item for item in values}

    def remove(self, machine_id: str) -> None:
        self._associations.pop(str(machine_id), None)

    def get(self, machine_id: str) -> DynamicMachineModelAssociation | None:
        return self._associations.get(str(machine_id))

    def all(self) -> tuple[DynamicMachineModelAssociation, ...]:
        return tuple(self._associations[key] for key in sorted(self._associations))


def resolve_dynamic_component_conductor_bindings(
    network: object,
    topology_snapshot: object,
    phase_domain_network: object,
    *,
    component_equipment: Mapping[str, tuple[str, str, str]],
    conductor_roles_by_equipment: Mapping[tuple[str, str], tuple[str, ...]],
):
    """Resolve explicit dynamic-component conductors to exact Core Bus nodes.

    component_equipment maps each solver component identity to
    (equipment_type, equipment_id, expected_bus_id). The separate conductor
    inventory is mandatory. No bus, phase, conductor, or terminal association
    is inferred from names, labels, nominal voltage, or machine parameters.
    """
    from core.network.phase_domain_conductor_network import (
        PhaseDomainConductorNetwork,
        PhaseDomainConnectionKind,
        PhaseDomainNodeKind,
    )
    from core.network.topology_snapshot import TopologySnapshot
    from core.solver.dynamics.component_contract import (
        DynamicComponentConductorBinding,
        validate_component_conductor_bindings,
    )

    if network is None or not callable(getattr(network, "get_by_identity", None)):
        raise TypeError("An authoritative Core Network is required.")
    if not isinstance(topology_snapshot, TopologySnapshot):
        raise TypeError("topology_snapshot must be the canonical TopologySnapshot.")
    if not isinstance(phase_domain_network, PhaseDomainConductorNetwork):
        raise TypeError("phase_domain_network must be PhaseDomainConductorNetwork.")
    if getattr(network, "topology_dirty", True):
        raise ValueError("Dynamic conductor binding requires clean captured Core topology.")
    canonical_snapshot = getattr(network, "topology_snapshot", None)
    if not isinstance(canonical_snapshot, TopologySnapshot) or canonical_snapshot != topology_snapshot:
        raise ValueError("Supplied topology snapshot is not the authoritative Network snapshot.")
    scope = (
        topology_snapshot.project_id,
        topology_snapshot.activation_generation,
        topology_snapshot.topology_revision,
    )
    graph_scope = (
        phase_domain_network.project_id,
        phase_domain_network.activation_generation,
        phase_domain_network.topology_revision,
    )
    if graph_scope != scope:
        raise ValueError(
            "Phase-domain graph project, activation generation and topology revision "
            "must match the canonical topology snapshot exactly."
        )
    if not isinstance(component_equipment, Mapping) or not component_equipment:
        raise ValueError("component_equipment must explicitly map every dynamic component.")
    if not isinstance(conductor_roles_by_equipment, Mapping):
        raise TypeError("conductor_roles_by_equipment must be an explicit mapping.")

    normalized_components: dict[str, tuple[str, str, str]] = {}
    used_equipment: set[str] = set()
    for raw_component_id, raw_target in component_equipment.items():
        if not isinstance(raw_component_id, str) or not raw_component_id.strip():
            raise ValueError("Dynamic component identities must be non-empty strings.")
        if not isinstance(raw_target, tuple) or len(raw_target) != 3:
            raise TypeError(
                "Each component target must be (equipment_type, equipment_id, expected_bus_id)."
            )
        equipment_type, equipment_id, expected_bus_id = raw_target
        values = (equipment_type, equipment_id, expected_bus_id)
        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValueError("Dynamic component equipment targets must contain three non-empty strings.")
        component_id = raw_component_id.strip()
        target = tuple(value.strip() for value in values)
        if target[0] not in {"generator", "motor", "load"}:
            raise ValueError(f"Unsupported dynamic equipment type {target[0]!r}.")
        if target[1] in used_equipment:
            raise ValueError("One Core equipment identity cannot be bound to multiple dynamic components.")
        used_equipment.add(target[1])
        if component_id in normalized_components:
            raise ValueError(f"Duplicate dynamic component identity {component_id!r}.")
        normalized_components[component_id] = target

    expected_inventory_keys = {(item[0], item[1]) for item in normalized_components.values()}
    if set(conductor_roles_by_equipment) != expected_inventory_keys:
        raise ValueError(
            "Explicit conductor inventory must cover exactly the mapped dynamic equipment identities."
        )

    bindings = []
    for component_id, (equipment_type, equipment_id, expected_bus_id) in sorted(normalized_components.items()):
        try:
            device = network.get_by_identity(equipment_id)
        except (KeyError, LookupError) as exc:
            raise ValueError(f"Unknown dynamic equipment identity {equipment_id!r}.") from exc
        actual_type = str(getattr(device, "TYPE", "")).strip().lower()
        if actual_type != equipment_type:
            raise ValueError(
                f"Dynamic equipment {equipment_id!r} has type {actual_type!r}, "
                f"not the explicitly mapped type {equipment_type!r}."
            )
        if getattr(device, "in_service", True) is not True:
            raise ValueError(f"Dynamic equipment {equipment_id!r} is not in service.")
        terminals = tuple(getattr(device, "terminals", ()) or ())
        if not terminals:
            terminal = getattr(device, "terminal", None)
            terminals = () if terminal is None else (terminal,)
        if len(terminals) != 1:
            raise ValueError(
                f"Dynamic equipment {equipment_id!r} must expose exactly one canonical Terminal."
            )
        terminal = terminals[0]
        terminal_role = getattr(terminal, "role", None)
        if (
            getattr(terminal, "owner", None) is not device
            or not isinstance(terminal_role, str)
            or not terminal_role.strip()
        ):
            raise ValueError(
                f"Dynamic equipment {equipment_id!r} does not expose an owned canonical Terminal."
            )
        attachments = tuple(
            item for item in topology_snapshot.equipment_bus_attachments
            if item.equipment_id == equipment_id
            and item.equipment_type == equipment_type
            and item.terminal_role == terminal_role
        )
        if len(attachments) != 1 or attachments[0].bus_attachment_id is None:
            raise ValueError(
                f"Dynamic equipment {equipment_id!r} requires exactly one canonical Bus attachment."
            )
        attachment = attachments[0]
        if attachment.bus_id != expected_bus_id:
            raise ValueError(
                f"Dynamic component {component_id!r} Bus identity contradicts Core topology: "
                f"expected {expected_bus_id!r}, found {attachment.bus_id!r}."
            )

        raw_roles = conductor_roles_by_equipment[(equipment_type, equipment_id)]
        if isinstance(raw_roles, (str, bytes)):
            raise TypeError("Physical conductor roles must be an ordered collection, not a string.")
        roles = tuple(raw_roles)
        if not roles or any(not isinstance(role, str) or not role.strip() for role in roles):
            raise ValueError(f"Dynamic equipment {equipment_id!r} requires explicit conductor roles.")
        normalized_roles = tuple(role.strip().upper() for role in roles)
        if len(normalized_roles) != len(set(normalized_roles)):
            raise ValueError(f"Dynamic equipment {equipment_id!r} has duplicate conductor roles.")

        terminal_nodes = tuple(
            node for node in phase_domain_network.nodes
            if node.kind is PhaseDomainNodeKind.EQUIPMENT_TERMINAL
            and node.equipment_id == equipment_id
            and node.terminal_role == terminal_role
        )
        if {node.conductor_role for node in terminal_nodes} != set(normalized_roles):
            raise ValueError(
                f"Phase-domain terminal conductor inventory for {equipment_id!r} "
                "does not exactly match the explicit dynamic conductor inventory."
            )

        for role in normalized_roles:
            matching_terminal_nodes = tuple(
                node for node in terminal_nodes if node.conductor_role == role
            )
            if len(matching_terminal_nodes) != 1:
                raise ValueError(
                    f"Expected one exact {role} terminal conductor node for {equipment_id!r}; "
                    f"found {len(matching_terminal_nodes)}."
                )
            terminal_node = matching_terminal_nodes[0]
            terminal_reference = terminal_node.topology_reference
            if (
                terminal_reference is None
                or not terminal_reference.is_terminal
                or terminal_reference.terminal_reference.object_id != equipment_id
                or terminal_reference.terminal_reference.equipment_type.value != equipment_type
                or terminal_reference.terminal_reference.terminal_role != terminal_role
            ):
                raise ValueError(
                    f"Dynamic equipment conductor node {terminal_node.node_id!r} "
                    "does not retain the exact canonical equipment-terminal reference."
                )
            incident = phase_domain_network.connections_for_node(terminal_node.node_id)
            bus_edges = tuple(
                edge for edge in incident
                if edge.kind is PhaseDomainConnectionKind.CONTINUITY
                and (
                    phase_domain_network.node(
                        edge.to_node_id if edge.from_node_id == terminal_node.node_id else edge.from_node_id
                    ).kind is PhaseDomainNodeKind.BUS_CONDUCTOR
                )
            )
            if len(bus_edges) != 1:
                raise ValueError(
                    f"Dynamic terminal conductor {terminal_node.node_id!r} must have exactly "
                    "one explicit continuity edge to its Bus attachment conductor."
                )
            edge = bus_edges[0]
            bus_node_id = edge.to_node_id if edge.from_node_id == terminal_node.node_id else edge.from_node_id
            bus_node = phase_domain_network.node(bus_node_id)
            bus_reference = bus_node.topology_reference
            if (
                bus_node.kind is not PhaseDomainNodeKind.BUS_CONDUCTOR
                or bus_node.conductor_role != role
                or bus_node.bus_id != expected_bus_id
                or bus_reference is None
                or not bus_reference.is_bus
                or bus_reference.bus_reference.object_id != expected_bus_id
                or bus_reference.bus_reference.attachment_id != attachment.bus_attachment_id
            ):
                raise ValueError(
                    f"Resolved Bus conductor for {equipment_id!r}/{role} does not match "
                    "the exact canonical Bus attachment."
                )
            bus_incident = phase_domain_network.connections_for_node(bus_node_id)
            busbar_edges = tuple(
                item for item in bus_incident
                if item.kind is PhaseDomainConnectionKind.CONTINUITY
                and phase_domain_network.node(
                    item.to_node_id if item.from_node_id == bus_node_id else item.from_node_id
                ).kind is PhaseDomainNodeKind.BUSBAR_CONDUCTOR
            )
            if len(busbar_edges) != 1:
                raise ValueError(
                    f"Bus attachment conductor {bus_node_id!r} must resolve to exactly one Busbar conductor."
                )
            busbar_node = phase_domain_network.node(
                busbar_edges[0].to_node_id
                if busbar_edges[0].from_node_id == bus_node_id
                else busbar_edges[0].from_node_id
            )
            if busbar_node.bus_id != expected_bus_id or busbar_node.conductor_role != role:
                raise ValueError("Resolved Busbar conductor identity or physical role is inconsistent.")

            bindings.append(DynamicComponentConductorBinding(
                component_id=component_id,
                equipment_id=equipment_id,
                equipment_type=equipment_type,
                terminal_role=terminal_role,
                conductor_id=terminal_node.conductor_id,
                conductor_role=role,
                equipment_conductor_node_id=terminal_node.node_id,
                bus_conductor_node_id=bus_node.node_id,
                bus_attachment_id=attachment.bus_attachment_id,
                bus_id=expected_bus_id,
                project_id=phase_domain_network.project_id,
                activation_generation=phase_domain_network.activation_generation,
                topology_revision=phase_domain_network.topology_revision,
            ))

    resolved = tuple(bindings)
    component_ids = tuple(sorted(normalized_components))
    for component_id in component_ids:
        validate_component_conductor_bindings(
            component_id,
            tuple(item for item in resolved if item.component_id == component_id),
            project_id=phase_domain_network.project_id,
            activation_generation=phase_domain_network.activation_generation,
            topology_revision=phase_domain_network.topology_revision,
        )
    return resolved


__all__ = [
    "DynamicMachineModelAssociation",
    "DynamicComponentModelAssociation",
    "DynamicComponentModelRegistry",
    "DynamicMachineModelRegistry",
    "resolve_dynamic_component_conductor_bindings",
]
