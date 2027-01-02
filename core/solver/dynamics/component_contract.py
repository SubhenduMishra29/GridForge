"""Versioned, solver-neutral contracts for heterogeneous dynamic components.

This module defines the immutable boundary between component physics and the
network/DAE integration layer. It deliberately contains no integrator,
network solver, plugin registry, or application orchestration.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from math import isfinite, isclose, sqrt
from types import MappingProxyType
from typing import Mapping, Protocol, Sequence, runtime_checkable

DYNAMIC_COMPONENT_CONTRACT_VERSION = 1


class DynamicComponentContractError(ValueError):
    """Raised when a dynamic component violates its declared contract."""


def _finite(value: float, field: str) -> float:
    result = float(value)
    if not isfinite(result):
        raise DynamicComponentContractError(f"{field} must be finite.")
    return result


@dataclass(frozen=True, slots=True)
class DynamicComponentIdentity:
    component_id: str
    model_id: str
    model_version: str
    contract_version: int = DYNAMIC_COMPONENT_CONTRACT_VERSION

    def __post_init__(self) -> None:
        for field in ("component_id", "model_id", "model_version"):
            if not str(getattr(self, field)).strip():
                raise DynamicComponentContractError(f"{field} cannot be empty.")
        if self.contract_version != DYNAMIC_COMPONENT_CONTRACT_VERSION:
            raise DynamicComponentContractError(
                f"Unsupported dynamic component contract version: {self.contract_version}."
            )


@dataclass(frozen=True, slots=True)
class DynamicStateDescriptor:
    name: str
    unit: str
    base: float
    initial_value: float
    initial_value_provenance: str

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.unit.strip():
            raise DynamicComponentContractError("State name and unit are required.")
        if not self.initial_value_provenance.strip():
            raise DynamicComponentContractError("Initial-value provenance is required.")
        object.__setattr__(self, "base", _finite(self.base, "state base"))
        object.__setattr__(
            self, "initial_value", _finite(self.initial_value, "initial state value")
        )
        if self.base <= 0.0:
            raise DynamicComponentContractError("State base must be greater than zero.")


@dataclass(frozen=True, slots=True)
class DynamicStageContext:
    simulation_time: float
    terminal_voltages_pu: Mapping[str, complex]
    external_inputs_pu: Mapping[str, float]
    topology_revision: int
    provenance: Mapping[str, str]
    terminal_bus_ids: Mapping[str, str] = field(default_factory=dict)
    terminal_voltage_bases_kv: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "simulation_time", _finite(self.simulation_time, "simulation_time")
        )
        if self.topology_revision < 0:
            raise DynamicComponentContractError("topology_revision cannot be negative.")
        voltages: dict[str, complex] = {}
        for key, value in self.terminal_voltages_pu.items():
            if not str(key).strip():
                raise DynamicComponentContractError("Terminal identity cannot be empty.")
            voltage = complex(value)
            if not isfinite(voltage.real) or not isfinite(voltage.imag):
                raise DynamicComponentContractError("Terminal voltages must be finite.")
            voltages[str(key)] = voltage
        inputs: dict[str, float] = {}
        for key, value in self.external_inputs_pu.items():
            if not str(key).strip():
                raise DynamicComponentContractError("External input identity cannot be empty.")
            inputs[str(key)] = _finite(value, f"external input {key}")
        provenance = {str(k): str(v) for k, v in self.provenance.items()}
        terminal_bus_ids = {str(k): str(v).strip() for k, v in self.terminal_bus_ids.items()}
        terminal_bases = {str(k): _finite(v, f"terminal voltage base {k}") for k, v in self.terminal_voltage_bases_kv.items()}
        if any(not key.strip() or not value for key, value in terminal_bus_ids.items()):
            raise DynamicComponentContractError("Terminal-to-Bus bindings require non-empty exact identities.")
        if any(not key.strip() or value <= 0.0 for key, value in terminal_bases.items()):
            raise DynamicComponentContractError("Terminal voltage bases must be positive and keyed by exact terminal identity.")
        if set(terminal_bus_ids) != set(terminal_bases):
            if terminal_bus_ids or terminal_bases:
                raise DynamicComponentContractError("Terminal Bus bindings and voltage bases must cover identical terminal identities.")
        if any(bus_id not in voltages for bus_id in terminal_bus_ids.values()):
            raise DynamicComponentContractError("Every bound terminal Bus must have a stage voltage in terminal_voltages_pu.")
        object.__setattr__(self, "terminal_voltages_pu", MappingProxyType(voltages))
        object.__setattr__(self, "external_inputs_pu", MappingProxyType(inputs))
        object.__setattr__(self, "provenance", MappingProxyType(provenance))
        object.__setattr__(self, "terminal_bus_ids", MappingProxyType(terminal_bus_ids))
        object.__setattr__(self, "terminal_voltage_bases_kv", MappingProxyType(terminal_bases))


@dataclass(frozen=True, slots=True)
class DynamicTerminalIdentity:
    """Canonical Core terminal identity; never inferred from a display label."""

    equipment_id: str
    terminal_role: str

    def __post_init__(self) -> None:
        for field in ("equipment_id", "terminal_role"):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip():
                raise DynamicComponentContractError(
                    f"Dynamic terminal {field} must be a non-empty string."
                )
            object.__setattr__(self, field, value.strip())

    @property
    def key(self) -> tuple[str, str]:
        return self.equipment_id, self.terminal_role


@dataclass(frozen=True, slots=True)
class DynamicTerminalOutput:
    terminal_id: str
    terminal_voltage_pu: complex
    current_injection_pu: complex
    active_power_pu: float
    reactive_power_pu: float
    current_base_a: float
    power_base_mva: float
    sign_convention: str = "positive_into_network"
    terminal_identity: DynamicTerminalIdentity | None = None
    voltage_base_kv: float | None = None
    base_convention: str | None = None
    phase_sequence: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.terminal_id, str) or not self.terminal_id.strip():
            raise DynamicComponentContractError("terminal_id cannot be empty.")
        if self.terminal_identity is not None and not isinstance(
            self.terminal_identity, DynamicTerminalIdentity
        ):
            raise DynamicComponentContractError(
                "terminal_identity must use DynamicTerminalIdentity when supplied."
            )
        for field in ("terminal_voltage_pu", "current_injection_pu"):
            value = complex(getattr(self, field))
            if not isfinite(value.real) or not isfinite(value.imag):
                raise DynamicComponentContractError(f"{field} must be finite.")
            object.__setattr__(self, field, value)
        for field in ("active_power_pu", "reactive_power_pu", "current_base_a", "power_base_mva"):
            object.__setattr__(self, field, _finite(getattr(self, field), field))
        if self.current_base_a <= 0.0 or self.power_base_mva <= 0.0:
            raise DynamicComponentContractError("Electrical bases must be greater than zero.")
        if self.sign_convention != "positive_into_network":
            raise DynamicComponentContractError(
                "Unsupported terminal current sign convention."
            )
        if self.voltage_base_kv is not None:
            voltage_base = _finite(self.voltage_base_kv, "voltage_base_kv")
            if voltage_base <= 0.0:
                raise DynamicComponentContractError("voltage_base_kv must be positive when supplied.")
            object.__setattr__(self, "voltage_base_kv", voltage_base)
        if self.base_convention is not None and self.base_convention != "three_phase_line_to_line_rms":
            raise DynamicComponentContractError(
                "Unsupported dynamic terminal base convention; expected explicit "
                "'three_phase_line_to_line_rms'."
            )
        if self.phase_sequence is not None and self.phase_sequence not in {"ABC", "ACB"}:
            raise DynamicComponentContractError("phase_sequence must be explicitly 'ABC' or 'ACB'.")


@dataclass(frozen=True, slots=True)
class DynamicComponentTerminalBinding:
    """Detached, provenance-bound mapping from a component terminal to a Core Bus.

    Core Terminal has no independent persisted ID. Its canonical identity is
    the owning equipment identity plus the exact, case-sensitive terminal role.
    """

    component_id: str
    equipment_id: str
    equipment_type: str
    terminal_role: str
    bus_id: str
    project_id: str
    activation_generation: int
    topology_revision: int

    def __post_init__(self) -> None:
        for field in (
            "component_id", "equipment_id", "equipment_type",
            "terminal_role", "bus_id", "project_id",
        ):
            value = str(getattr(self, field)).strip()
            if not value:
                raise DynamicComponentContractError(f"{field} cannot be empty.")
            object.__setattr__(self, field, value)
        if isinstance(self.activation_generation, bool) or not isinstance(self.activation_generation, int) or self.activation_generation < 1:
            raise DynamicComponentContractError("activation_generation must be a positive integer.")
        if isinstance(self.topology_revision, bool) or not isinstance(self.topology_revision, int) or self.topology_revision < 0:
            raise DynamicComponentContractError("topology_revision must be a non-negative integer.")

    @property
    def terminal_identity(self) -> tuple[str, str]:
        """Return Core's canonical terminal identity: (equipment_id, role)."""
        return self.equipment_id, self.terminal_role


@dataclass(frozen=True, slots=True)
class DynamicComponentConductorBinding:
    """Exact, detached mapping for one physical conductor of a component terminal.

    This record deliberately captures identity only. Electrical base conversion
    and current injection are separate contracts and must not be inferred from
    conductor role, equipment type, or Bus nominal voltage.
    """

    component_id: str
    equipment_id: str
    equipment_type: str
    terminal_role: str
    conductor_id: str
    conductor_role: str
    equipment_conductor_node_id: str
    bus_conductor_node_id: str
    bus_attachment_id: str
    bus_id: str
    project_id: str
    activation_generation: int
    topology_revision: int

    def __post_init__(self) -> None:
        for field in (
            "component_id", "equipment_id", "equipment_type", "terminal_role",
            "conductor_id", "conductor_role", "equipment_conductor_node_id",
            "bus_conductor_node_id", "bus_attachment_id", "bus_id", "project_id",
        ):
            value = str(getattr(self, field)).strip()
            if not value:
                raise DynamicComponentContractError(f"{field} cannot be empty.")
            object.__setattr__(self, field, value)
        role = self.conductor_role.upper()
        if role not in {"A", "B", "C", "N", "PE", "SHIELD", "PILOT", "OTHER"}:
            raise DynamicComponentContractError(
                f"Unsupported physical conductor role {self.conductor_role!r}."
            )
        object.__setattr__(self, "conductor_role", role)
        if isinstance(self.activation_generation, bool) or not isinstance(self.activation_generation, int) or self.activation_generation < 1:
            raise DynamicComponentContractError("activation_generation must be a positive integer.")
        if isinstance(self.topology_revision, bool) or not isinstance(self.topology_revision, int) or self.topology_revision < 0:
            raise DynamicComponentContractError("topology_revision must be a non-negative integer.")
        if self.equipment_conductor_node_id == self.bus_conductor_node_id:
            raise DynamicComponentContractError(
                "Equipment and Bus conductor node identities must remain distinct."
            )

    @property
    def terminal_identity(self) -> tuple[str, str]:
        return self.equipment_id, self.terminal_role

    @property
    def conductor_identity(self) -> tuple[str, str, str]:
        return self.equipment_id, self.terminal_role, self.conductor_id


def validate_component_conductor_bindings(
    component_id: str,
    bindings: Sequence[DynamicComponentConductorBinding],
    *,
    project_id: str,
    activation_generation: int,
    topology_revision: int,
) -> tuple[DynamicComponentConductorBinding, ...]:
    """Validate a complete captured conductor-binding set for one component.

    The caller supplies the expected activation scope. This function does not
    resolve topology or manufacture missing phase/conductor associations.
    """
    identity = str(component_id).strip()
    project = str(project_id).strip()
    if not identity or not project:
        raise DynamicComponentContractError("component_id and project_id are required.")
    if isinstance(activation_generation, bool) or not isinstance(activation_generation, int) or activation_generation < 1:
        raise DynamicComponentContractError("activation_generation must be a positive integer.")
    if isinstance(topology_revision, bool) or not isinstance(topology_revision, int) or topology_revision < 0:
        raise DynamicComponentContractError("topology_revision must be a non-negative integer.")
    items = tuple(bindings)
    if not items or any(not isinstance(item, DynamicComponentConductorBinding) for item in items):
        raise DynamicComponentContractError(
            "A component requires one or more typed physical-conductor bindings."
        )
    if any(item.component_id != identity for item in items):
        raise DynamicComponentContractError(
            "Conductor bindings must belong to the exact requested component identity."
        )
    if any(
        item.project_id != project
        or item.activation_generation != activation_generation
        or item.topology_revision != topology_revision
        for item in items
    ):
        raise DynamicComponentContractError(
            "Conductor binding project, activation, and topology provenance must match exactly."
        )
    conductor_keys = tuple(item.conductor_identity for item in items)
    bus_nodes = tuple(item.bus_conductor_node_id for item in items)
    if len(conductor_keys) != len(set(conductor_keys)):
        raise DynamicComponentContractError("Duplicate physical conductor bindings are not permitted.")
    if len(bus_nodes) != len(set(bus_nodes)):
        raise DynamicComponentContractError("A component cannot bind multiple outputs to one Bus conductor node.")
    terminal_roles = {item.terminal_identity for item in items}
    if len(terminal_roles) != 1:
        raise DynamicComponentContractError(
            "One conductor-binding set must describe exactly one canonical equipment terminal."
        )
    return items


@dataclass(frozen=True, slots=True)
class DynamicMechanicalPowerOutput:
    """One stage-local governor/prime-mover contribution to a canonical machine.

    Power is expressed on the exact system MVA base carried by the coupled
    algebraic stage input. It replaces that machine's static mechanical-power
    input for this derivative evaluation only; it is never a Core mutation.
    """

    component_id: str
    machine_id: str
    mechanical_power_pu: float
    system_power_base_mva: float
    project_id: str
    activation_generation: int
    topology_revision: int
    simulation_time: float
    sign_convention: str = "positive_into_machine"

    def __post_init__(self) -> None:
        for name in ("component_id", "machine_id", "project_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise DynamicComponentContractError(f"{name} must be a non-empty exact identity.")
            object.__setattr__(self, name, value.strip())
        power = _finite(self.mechanical_power_pu, "mechanical_power_pu")
        base = _finite(self.system_power_base_mva, "system_power_base_mva")
        time = _finite(self.simulation_time, "simulation_time")
        if base <= 0.0:
            raise DynamicComponentContractError("system_power_base_mva must be positive.")
        if time < 0.0:
            raise DynamicComponentContractError("simulation_time cannot be negative.")
        if isinstance(self.activation_generation, bool) or not isinstance(self.activation_generation, int) or self.activation_generation < 1:
            raise DynamicComponentContractError("activation_generation must be a positive integer.")
        if isinstance(self.topology_revision, bool) or not isinstance(self.topology_revision, int) or self.topology_revision < 0:
            raise DynamicComponentContractError("topology_revision must be a non-negative integer.")
        if self.sign_convention != "positive_into_machine":
            raise DynamicComponentContractError("Mechanical power must use positive_into_machine sign convention.")
        object.__setattr__(self, "mechanical_power_pu", power)
        object.__setattr__(self, "system_power_base_mva", base)
        object.__setattr__(self, "simulation_time", time)


@dataclass(frozen=True, slots=True)
class DynamicComponentEvaluation:
    derivatives: tuple[float, ...]
    terminal_outputs: tuple[DynamicTerminalOutput, ...]
    mechanical_power_outputs: tuple[DynamicMechanicalPowerOutput, ...] = ()
    sampled_outputs: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        derivatives = tuple(_finite(v, "state derivative") for v in self.derivatives)
        outputs = tuple(self.terminal_outputs)
        mechanical_outputs = tuple(self.mechanical_power_outputs)
        sampled = {str(key).strip(): _finite(value, "sampled output") for key, value in self.sampled_outputs.items()}
        if any(not key for key in sampled):
            raise DynamicComponentContractError("Sampled output names cannot be empty.")
        if not all(isinstance(item, DynamicTerminalOutput) for item in outputs):
            raise DynamicComponentContractError("Terminal outputs must use the typed output contract.")
        if not all(isinstance(item, DynamicMechanicalPowerOutput) for item in mechanical_outputs):
            raise DynamicComponentContractError("Mechanical power outputs must use DynamicMechanicalPowerOutput.")
        if len({item.machine_id for item in mechanical_outputs}) != len(mechanical_outputs):
            raise DynamicComponentContractError("A component cannot publish mechanical power twice for one machine.")
        object.__setattr__(self, "derivatives", derivatives)
        object.__setattr__(self, "terminal_outputs", outputs)
        object.__setattr__(self, "mechanical_power_outputs", mechanical_outputs)
        object.__setattr__(self, "sampled_outputs", MappingProxyType(sampled))


@dataclass(frozen=True, slots=True)
class DynamicInitializationResult:
    state: tuple[float, ...]
    equilibrium_residual_norm: float
    equilibrium_tolerance: float
    equilibrium_verified: bool
    provenance: Mapping[str, str]

    def __post_init__(self) -> None:
        state = tuple(_finite(v, "initial state") for v in self.state)
        residual = _finite(self.equilibrium_residual_norm, "equilibrium residual")
        tolerance = _finite(self.equilibrium_tolerance, "equilibrium tolerance")
        if residual < 0.0 or tolerance <= 0.0:
            raise DynamicComponentContractError("Residual must be non-negative and tolerance positive.")
        if self.equilibrium_verified and residual > tolerance:
            raise DynamicComponentContractError(
                "Verified equilibrium residual exceeds its declared tolerance."
            )
        object.__setattr__(self, "state", state)
        object.__setattr__(self, "equilibrium_residual_norm", residual)
        object.__setattr__(self, "equilibrium_tolerance", tolerance)
        object.__setattr__(
            self, "provenance",
            MappingProxyType({str(k): str(v) for k, v in self.provenance.items()}),
        )


@runtime_checkable
class DynamicComponent(Protocol):
    """Minimal pure-physics interface consumed by a DAE composition."""

    @property
    def identity(self) -> DynamicComponentIdentity: ...

    @property
    def state_descriptors(self) -> Sequence[DynamicStateDescriptor]: ...

    def initialize(self, context: DynamicStageContext) -> DynamicInitializationResult: ...

    def evaluate(
        self, context: DynamicStageContext, state: Sequence[float]
    ) -> DynamicComponentEvaluation: ...


def validate_component_evaluation(
    component: DynamicComponent,
    state: Sequence[float],
    evaluation: DynamicComponentEvaluation,
) -> None:
    """Fail closed on state/evaluation dimensions or duplicate terminal outputs."""
    descriptors = tuple(component.state_descriptors)
    values = tuple(_finite(v, "component state") for v in state)
    if len(values) != len(descriptors):
        raise DynamicComponentContractError(
            f"{component.identity.component_id} state has {len(values)} values; "
            f"{len(descriptors)} were declared."
        )
    if len(evaluation.derivatives) != len(descriptors):
        raise DynamicComponentContractError(
            f"{component.identity.component_id} returned {len(evaluation.derivatives)} "
            f"derivatives for {len(descriptors)} declared states."
        )
    # Typed identities are the only identities eligible for Core binding.
    # Legacy terminal_id values remain accepted for v1 component compatibility,
    # but are deliberately kept in a separate namespace and cannot be resolved
    # to equipment terminals by label, order, or proximity.
    output_keys = [
        ("core", *output.terminal_identity.key)
        if output.terminal_identity is not None
        else ("legacy", output.terminal_id)
        for output in evaluation.terminal_outputs
    ]
    if len(output_keys) != len(set(output_keys)):
        raise DynamicComponentContractError("A component cannot publish a terminal output twice.")
    if any(item.component_id != component.identity.component_id for item in evaluation.mechanical_power_outputs):
        raise DynamicComponentContractError(
            "Mechanical power output source identity must match the registered component identity."
        )





def resolve_component_terminal_outputs(
    component_id: str,
    outputs: Sequence[DynamicTerminalOutput],
    bindings: Sequence[DynamicComponentTerminalBinding],
) -> tuple[tuple[DynamicTerminalOutput, DynamicComponentTerminalBinding], ...]:
    """Resolve outputs only through exact, captured Core terminal identities.

    Legacy opaque labels are intentionally rejected here. The caller must
    supply the detached Application bindings captured for the same component.
    """
    if not isinstance(component_id, str) or not component_id.strip():
        raise DynamicComponentContractError("component_id is required for terminal binding.")
    output_items = tuple(outputs)
    binding_items = tuple(bindings)
    if any(not isinstance(item, DynamicTerminalOutput) for item in output_items):
        raise DynamicComponentContractError("Terminal outputs must use DynamicTerminalOutput.")
    if any(not isinstance(item, DynamicComponentTerminalBinding) for item in binding_items):
        raise DynamicComponentContractError("Terminal bindings must use DynamicComponentTerminalBinding.")
    output_identities = [
        item.terminal_identity.key
        for item in output_items
        if item.terminal_identity is not None
    ]
    if len(output_identities) != len(output_items):
        raise DynamicComponentContractError(
            "Legacy terminal_id labels cannot be resolved to Core terminal bindings."
        )
    if len(output_identities) != len(set(output_identities)):
        raise DynamicComponentContractError("A component cannot publish a terminal output twice.")

    resolved: list[tuple[DynamicTerminalOutput, DynamicComponentTerminalBinding]] = []
    for output in output_items:
        matches = tuple(
            binding for binding in binding_items
            if binding.component_id == component_id.strip()
            and binding.terminal_identity == output.terminal_identity.key
        )
        if len(matches) != 1:
            raise DynamicComponentContractError(
                f"Component {component_id!r} terminal {output.terminal_identity.key!r} "
                f"requires exactly one captured Core binding; found {len(matches)}."
            )
        resolved.append((output, matches[0]))
    return tuple(resolved)


def validate_initialization(
    component: DynamicComponent, result: DynamicInitializationResult
) -> None:
    """Validate initial state size and require explicit equilibrium evidence."""
    if len(result.state) != len(tuple(component.state_descriptors)):
        raise DynamicComponentContractError("Initial state dimension does not match the component contract.")
    if not result.equilibrium_verified:
        raise DynamicComponentContractError(
            f"{component.identity.component_id} initialization is not equilibrium-verified."
        )




@dataclass(frozen=True, slots=True)
class DynamicCurrentBaseConversion:
    """Auditable conversion of one balanced three-phase terminal current base."""

    terminal_identity: DynamicTerminalIdentity
    component_current_pu: complex
    physical_current_a: complex
    system_current_pu: complex
    component_power_base_mva: float
    component_voltage_base_kv: float
    system_power_base_mva: float
    system_voltage_base_kv: float

    def __post_init__(self) -> None:
        if not isinstance(self.terminal_identity, DynamicTerminalIdentity):
            raise DynamicComponentContractError("Current-base conversion requires canonical terminal identity.")
        for field in ("component_current_pu", "physical_current_a", "system_current_pu"):
            value = complex(getattr(self, field))
            if not isfinite(value.real) or not isfinite(value.imag):
                raise DynamicComponentContractError(f"{field} must be finite.")
            object.__setattr__(self, field, value)
        for field in (
            "component_power_base_mva", "component_voltage_base_kv",
            "system_power_base_mva", "system_voltage_base_kv",
        ):
            value = _finite(getattr(self, field), field)
            if value <= 0.0:
                raise DynamicComponentContractError(f"{field} must be positive.")
            object.__setattr__(self, field, value)


def convert_dynamic_terminal_current_to_system_pu(
    output: DynamicTerminalOutput,
    *,
    system_power_base_mva: float,
    system_voltage_base_kv: float,
) -> DynamicCurrentBaseConversion:
    """Convert current using explicit three-phase MVA and line-line RMS kV bases."""
    if not isinstance(output, DynamicTerminalOutput):
        raise DynamicComponentContractError("output must be DynamicTerminalOutput.")
    if output.terminal_identity is None:
        raise DynamicComponentContractError("Current-base conversion requires canonical Core terminal identity.")
    if output.base_convention != "three_phase_line_to_line_rms" or output.voltage_base_kv is None:
        raise DynamicComponentContractError(
            "Current-base conversion requires explicit three_phase_line_to_line_rms "
            "convention and component voltage base."
        )
    from core.base.per_unit import PerUnitSystem

    component_power = _finite(output.power_base_mva, "component power base")
    component_voltage = _finite(output.voltage_base_kv, "component voltage base")
    system_power = _finite(system_power_base_mva, "system power base")
    system_voltage = _finite(system_voltage_base_kv, "system voltage base")
    if min(component_power, component_voltage, system_power, system_voltage) <= 0.0:
        raise DynamicComponentContractError("All component and system electrical bases must be positive.")
    component_base_current_a = PerUnitSystem(component_power).i_base(component_voltage) * 1000.0
    if not isclose(output.current_base_a, component_base_current_a, rel_tol=1e-6, abs_tol=1e-6):
        raise DynamicComponentContractError(
            "Declared component current base is inconsistent with its three-phase "
            "MVA and line-to-line RMS voltage bases."
        )
    system_base_current_a = PerUnitSystem(system_power).i_base(system_voltage) * 1000.0
    physical_current_a = output.current_injection_pu * output.current_base_a
    system_current_pu = physical_current_a / system_base_current_a
    return DynamicCurrentBaseConversion(
        terminal_identity=output.terminal_identity,
        component_current_pu=output.current_injection_pu,
        physical_current_a=physical_current_a,
        system_current_pu=system_current_pu,
        component_power_base_mva=component_power,
        component_voltage_base_kv=component_voltage,
        system_power_base_mva=system_power,
        system_voltage_base_kv=system_voltage,
    )


@dataclass(frozen=True, slots=True)
class DynamicConductorCurrentInjection:
    """One phase-current injection bound to an exact physical conductor."""

    component_id: str
    equipment_id: str
    terminal_role: str
    conductor_id: str
    conductor_role: str
    equipment_conductor_node_id: str
    bus_conductor_node_id: str
    bus_attachment_id: str
    bus_id: str
    current_a: complex
    current_system_pu: complex
    phase_sequence: str
    project_id: str
    activation_generation: int
    topology_revision: int
    sign_convention: str
    component_power_base_mva: float
    component_voltage_base_kv: float
    system_power_base_mva: float
    system_voltage_base_kv: float

    def __post_init__(self) -> None:
        for field in (
            "component_id", "equipment_id", "terminal_role", "conductor_id",
            "conductor_role", "equipment_conductor_node_id", "bus_conductor_node_id",
            "bus_attachment_id", "bus_id", "project_id",
        ):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip():
                raise DynamicComponentContractError(f"{field} cannot be empty.")
            object.__setattr__(self, field, value.strip())
        role = self.conductor_role.upper()
        if role not in {"A", "B", "C"}:
            raise DynamicComponentContractError("Positive-sequence phase injection supports only A/B/C conductors.")
        object.__setattr__(self, "conductor_role", role)
        if self.phase_sequence not in {"ABC", "ACB"}:
            raise DynamicComponentContractError("phase_sequence must be explicitly 'ABC' or 'ACB'.")
        if self.sign_convention != "positive_into_network":
            raise DynamicComponentContractError("Conductor injection direction must be explicitly positive_into_network.")
        for field in ("current_a", "current_system_pu"):
            value = complex(getattr(self, field))
            if not isfinite(value.real) or not isfinite(value.imag):
                raise DynamicComponentContractError(f"{field} must be finite.")
            object.__setattr__(self, field, value)
        for field in ("component_power_base_mva", "component_voltage_base_kv", "system_power_base_mva", "system_voltage_base_kv"):
            value = _finite(getattr(self, field), field)
            if value <= 0.0:
                raise DynamicComponentContractError(f"{field} must be positive.")
            object.__setattr__(self, field, value)
        if isinstance(self.activation_generation, bool) or not isinstance(self.activation_generation, int) or self.activation_generation < 1:
            raise DynamicComponentContractError("activation_generation must be positive.")
        if isinstance(self.topology_revision, bool) or not isinstance(self.topology_revision, int) or self.topology_revision < 0:
            raise DynamicComponentContractError("topology_revision must be non-negative.")


def map_positive_sequence_current_to_conductors(
    component_id: str,
    output: DynamicTerminalOutput,
    conversion: DynamicCurrentBaseConversion,
    bindings: Sequence[DynamicComponentConductorBinding],
) -> tuple[DynamicConductorCurrentInjection, ...]:
    """Map a declared balanced positive-sequence current onto exact ABC bindings.

    This creates physical-conductor records only. It does not collapse them
    back into the positive-sequence Y-bus or inject them into a DAE solve.
    """
    identity = str(component_id).strip()
    if not identity or not isinstance(output, DynamicTerminalOutput):
        raise DynamicComponentContractError("A component identity and typed terminal output are required.")
    if not isinstance(conversion, DynamicCurrentBaseConversion):
        raise DynamicComponentContractError("A validated current-base conversion is required.")
    if output.terminal_identity is None or output.terminal_identity != conversion.terminal_identity:
        raise DynamicComponentContractError("Current conversion and output terminal identities must match exactly.")
    if output.phase_sequence not in {"ABC", "ACB"}:
        raise DynamicComponentContractError("Positive-sequence mapping requires explicit ABC/ACB phase sequence.")
    raw_bindings = tuple(bindings)
    if not raw_bindings or any(not isinstance(item, DynamicComponentConductorBinding) for item in raw_bindings):
        raise DynamicComponentContractError("Typed physical-conductor bindings are required.")
    items = validate_component_conductor_bindings(
        identity,
        raw_bindings,
        project_id=raw_bindings[0].project_id,
        activation_generation=raw_bindings[0].activation_generation,
        topology_revision=raw_bindings[0].topology_revision,
    )
    if any(item.terminal_identity != conversion.terminal_identity.key for item in items):
        raise DynamicComponentContractError("Conductor bindings do not match the exact Core terminal.")
    if len({item.bus_id for item in items}) != 1 or len({item.equipment_id for item in items}) != 1:
        raise DynamicComponentContractError("ABC conductor bindings must belong to one equipment terminal and one Bus.")
    by_role = {item.conductor_role: item for item in items}
    if set(by_role) != {"A", "B", "C"} or len(items) != 3:
        raise DynamicComponentContractError(
            "Balanced positive-sequence mapping requires exactly one A, B and C conductor; "
            "neutral/earth/auxiliary current paths require a separate model."
        )
    rotation = complex(-0.5, sqrt(3.0) / 2.0)
    factors = (
        {"A": 1.0 + 0.0j, "B": rotation.conjugate(), "C": rotation}
        if output.phase_sequence == "ABC"
        else {"A": 1.0 + 0.0j, "B": rotation, "C": rotation.conjugate()}
    )
    result = []
    for role in ("A", "B", "C"):
        binding = by_role[role]
        factor = factors[role]
        result.append(DynamicConductorCurrentInjection(
            component_id=identity,
            equipment_id=binding.equipment_id,
            terminal_role=binding.terminal_role,
            conductor_id=binding.conductor_id,
            conductor_role=role,
            equipment_conductor_node_id=binding.equipment_conductor_node_id,
            bus_conductor_node_id=binding.bus_conductor_node_id,
            bus_attachment_id=binding.bus_attachment_id,
            bus_id=binding.bus_id,
            current_a=conversion.physical_current_a * factor,
            current_system_pu=conversion.system_current_pu * factor,
            phase_sequence=output.phase_sequence,
            project_id=binding.project_id,
            activation_generation=binding.activation_generation,
            topology_revision=binding.topology_revision,
            sign_convention=output.sign_convention,
            component_power_base_mva=conversion.component_power_base_mva,
            component_voltage_base_kv=conversion.component_voltage_base_kv,
            system_power_base_mva=conversion.system_power_base_mva,
            system_voltage_base_kv=conversion.system_voltage_base_kv,
        ))
    return tuple(result)




@dataclass(frozen=True, slots=True)
class DynamicPositiveSequenceCurrentInjection:
    """Auditable positive-sequence reduction of one physical ABC terminal set."""

    component_id: str
    equipment_id: str
    terminal_role: str
    bus_id: str
    current_a: complex
    current_system_pu: complex
    phase_sequence: str
    conductor_ids: tuple[str, str, str]
    equipment_conductor_node_ids: tuple[str, str, str]
    bus_conductor_node_ids: tuple[str, str, str]
    bus_attachment_ids: tuple[str, str, str]
    system_power_base_mva: float
    system_voltage_base_kv: float
    sign_convention: str
    project_id: str
    activation_generation: int
    topology_revision: int

    def __post_init__(self) -> None:
        for field in ("component_id", "equipment_id", "terminal_role", "bus_id", "project_id"):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip():
                raise DynamicComponentContractError(f"{field} cannot be empty.")
            object.__setattr__(self, field, value.strip())
        if self.phase_sequence not in {"ABC", "ACB"}:
            raise DynamicComponentContractError("phase_sequence must be explicitly 'ABC' or 'ACB'.")
        conductor_ids = tuple(str(item).strip() for item in self.conductor_ids)
        if len(conductor_ids) != 3 or any(not item for item in conductor_ids) or len(set(conductor_ids)) != 3:
            raise DynamicComponentContractError("Positive-sequence reduction requires three distinct conductor identities.")
        object.__setattr__(self, "conductor_ids", conductor_ids)
        for field in ("equipment_conductor_node_ids", "bus_conductor_node_ids", "bus_attachment_ids"):
            values = tuple(str(item).strip() for item in getattr(self, field))
            if len(values) != 3 or any(not item for item in values) or len(set(values)) != 3:
                raise DynamicComponentContractError(f"{field} must contain three distinct exact phase identities.")
            object.__setattr__(self, field, values)
        for field in ("system_power_base_mva", "system_voltage_base_kv"):
            value = _finite(getattr(self, field), field)
            if value <= 0.0:
                raise DynamicComponentContractError(f"{field} must be positive.")
            object.__setattr__(self, field, value)
        if self.sign_convention != "positive_into_network":
            raise DynamicComponentContractError("Positive-sequence injection direction must be positive_into_network.")
        for field in ("current_a", "current_system_pu"):
            value = complex(getattr(self, field))
            if not isfinite(value.real) or not isfinite(value.imag):
                raise DynamicComponentContractError(f"{field} must be finite.")
            object.__setattr__(self, field, value)
        if isinstance(self.activation_generation, bool) or not isinstance(self.activation_generation, int) or self.activation_generation < 1:
            raise DynamicComponentContractError("activation_generation must be positive.")
        if isinstance(self.topology_revision, bool) or not isinstance(self.topology_revision, int) or self.topology_revision < 0:
            raise DynamicComponentContractError("topology_revision must be non-negative.")


def reduce_abc_conductor_injections_to_positive_sequence(
    injections: Sequence[DynamicConductorCurrentInjection],
) -> tuple[DynamicPositiveSequenceCurrentInjection, ...]:
    """Reduce complete balanced ABC/ACB terminal sets into positive-sequence current.

    This is the explicit boundary between physical phase-current records and
    the existing positive-sequence network model. It does not model zero- or
    negative-sequence network response.
    """
    items = tuple(injections)
    if any(not isinstance(item, DynamicConductorCurrentInjection) for item in items):
        raise DynamicComponentContractError("Positive-sequence reduction accepts typed conductor injections only.")
    groups: dict[tuple[str, str, str, str, str, int, int, str], list[DynamicConductorCurrentInjection]] = {}
    for item in items:
        key = (
            item.component_id, item.equipment_id, item.terminal_role, item.bus_id,
            item.project_id, item.activation_generation, item.topology_revision,
            item.phase_sequence,
        )
        groups.setdefault(key, []).append(item)
    result = []
    rotation = complex(-0.5, sqrt(3.0) / 2.0)
    for key in sorted(groups):
        group = groups[key]
        roles = tuple(item.conductor_role for item in group)
        if len(group) != 3 or set(roles) != {"A", "B", "C"}:
            raise DynamicComponentContractError(
                f"Positive-sequence reduction requires exactly one A/B/C injection per terminal; group={key!r}."
            )
        if len({item.conductor_id for item in group}) != 3:
            raise DynamicComponentContractError("Positive-sequence reduction received duplicate conductor identities.")
        if len({item.bus_attachment_id for item in group}) != 3:
            raise DynamicComponentContractError("Each physical phase conductor must retain its own exact Bus attachment.")
        by_role = {item.conductor_role: item for item in group}
        ia, ib, ic = (by_role[role] for role in ("A", "B", "C"))
        if len({(item.system_power_base_mva, item.system_voltage_base_kv, item.sign_convention) for item in group}) != 1:
            raise DynamicComponentContractError("A physical ABC terminal set must share identical system bases and current direction.")
        if len({item.bus_conductor_node_id for item in group}) != 3:
            raise DynamicComponentContractError("Each phase injection must retain a distinct exact Bus conductor node.")
        if key[-1] == "ABC":
            factor_b, factor_c = rotation, rotation.conjugate()
        else:
            factor_b, factor_c = rotation.conjugate(), rotation
        current_a = (ia.current_a + factor_b * ib.current_a + factor_c * ic.current_a) / 3.0
        current_system_pu = (
            ia.current_system_pu
            + factor_b * ib.current_system_pu
            + factor_c * ic.current_system_pu
        ) / 3.0
        result.append(DynamicPositiveSequenceCurrentInjection(
            component_id=key[0],
            equipment_id=key[1],
            terminal_role=key[2],
            bus_id=key[3],
            current_a=current_a,
            current_system_pu=current_system_pu,
            phase_sequence=key[7],
            conductor_ids=(ia.conductor_id, ib.conductor_id, ic.conductor_id),
            equipment_conductor_node_ids=(ia.equipment_conductor_node_id, ib.equipment_conductor_node_id, ic.equipment_conductor_node_id),
            bus_conductor_node_ids=(ia.bus_conductor_node_id, ib.bus_conductor_node_id, ic.bus_conductor_node_id),
            bus_attachment_ids=(ia.bus_attachment_id, ib.bus_attachment_id, ic.bus_attachment_id),
            system_power_base_mva=ia.system_power_base_mva,
            system_voltage_base_kv=ia.system_voltage_base_kv,
            sign_convention=ia.sign_convention,
            project_id=key[4],
            activation_generation=key[5],
            topology_revision=key[6],
        ))
    return tuple(result)

@dataclass(frozen=True, slots=True)
class DynamicAlgebraicInjectionNode:
    """Current contribution aggregated at one exact positive-sequence Bus node."""

    bus_id: str
    current_system_pu: complex
    contributions: tuple[DynamicPositiveSequenceCurrentInjection, ...]
    project_id: str
    activation_generation: int
    topology_revision: int
    system_power_base_mva: float
    system_voltage_base_kv: float

    def __post_init__(self) -> None:
        for field in ("bus_id", "project_id"):
            value = str(getattr(self, field)).strip()
            if not value:
                raise DynamicComponentContractError(f"{field} cannot be empty.")
            object.__setattr__(self, field, value)
        contributions = tuple(self.contributions)
        if not contributions or any(not isinstance(item, DynamicPositiveSequenceCurrentInjection) for item in contributions):
            raise DynamicComponentContractError("An algebraic injection node requires typed positive-sequence contributions.")
        for item in contributions:
            if (item.bus_id, item.project_id, item.activation_generation, item.topology_revision) != (
                self.bus_id, self.project_id, self.activation_generation, self.topology_revision
            ):
                raise DynamicComponentContractError("Aggregated contributions must share exact Bus and lifecycle provenance.")
            if not isclose(item.system_power_base_mva, self.system_power_base_mva, rel_tol=1e-9, abs_tol=1e-12):
                raise DynamicComponentContractError("Aggregated contributions must share the same system MVA base.")
            if not isclose(item.system_voltage_base_kv, self.system_voltage_base_kv, rel_tol=1e-9, abs_tol=1e-12):
                raise DynamicComponentContractError("Aggregated contributions at one Bus must share the same voltage base.")
        identities = tuple((item.component_id, item.equipment_id, item.terminal_role) for item in contributions)
        if len(identities) != len(set(identities)):
            raise DynamicComponentContractError("Duplicate component-terminal contributions at one injection node are not permitted.")
        current = complex(self.current_system_pu)
        if not isfinite(current.real) or not isfinite(current.imag):
            raise DynamicComponentContractError("Aggregated system per-unit current must be finite.")
        expected = sum((item.current_system_pu for item in contributions), 0j)
        if not isclose(current.real, expected.real, rel_tol=1e-10, abs_tol=1e-12) or not isclose(current.imag, expected.imag, rel_tol=1e-10, abs_tol=1e-12):
            raise DynamicComponentContractError("Aggregated node current does not equal the sum of its retained contributions.")
        for field in ("system_power_base_mva", "system_voltage_base_kv"):
            value = _finite(getattr(self, field), field)
            if value <= 0.0:
                raise DynamicComponentContractError(f"{field} must be positive.")
            object.__setattr__(self, field, value)
        object.__setattr__(self, "current_system_pu", current)
        object.__setattr__(self, "contributions", tuple(sorted(contributions, key=lambda item: (item.component_id, item.equipment_id, item.terminal_role))))


@dataclass(frozen=True, slots=True)
class DynamicAlgebraicInjectionInput:
    """Immutable, provenance-bound component-current input for one DAE stage."""

    simulation_time: float
    project_id: str
    activation_generation: int
    topology_revision: int
    source_revision: tuple[int, int, int, int]
    system_power_base_mva: float
    nodes: tuple[DynamicAlgebraicInjectionNode, ...]
    fingerprint: str = ""

    def __post_init__(self) -> None:
        time = _finite(self.simulation_time, "simulation_time")
        project = str(self.project_id).strip()
        if not project:
            raise DynamicComponentContractError("Injection input project_id cannot be empty.")
        if isinstance(self.activation_generation, bool) or not isinstance(self.activation_generation, int) or self.activation_generation < 1:
            raise DynamicComponentContractError("Injection input activation_generation must be positive.")
        if isinstance(self.topology_revision, bool) or not isinstance(self.topology_revision, int) or self.topology_revision < 0:
            raise DynamicComponentContractError("Injection input topology_revision must be non-negative.")
        revision = tuple(self.source_revision)
        if len(revision) != 4 or any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in revision) or revision[1] != self.topology_revision:
            raise DynamicComponentContractError("Injection input source_revision must contain four non-negative integers and match topology_revision.")
        base = _finite(self.system_power_base_mva, "system_power_base_mva")
        if base <= 0.0:
            raise DynamicComponentContractError("Injection input system MVA base must be positive.")
        nodes = tuple(self.nodes)
        if any(not isinstance(item, DynamicAlgebraicInjectionNode) for item in nodes):
            raise DynamicComponentContractError("Injection input nodes must use typed algebraic node aggregates.")
        # An empty node tuple is the explicit zero-injection case for control-only
        # components. It is not a fabricated zero-current terminal contribution.
        if len({item.bus_id for item in nodes}) != len(nodes):
            raise DynamicComponentContractError("Injection input must contain exactly one aggregate per exact Bus node.")
        for node in nodes:
            if (node.project_id, node.activation_generation, node.topology_revision) != (project, self.activation_generation, self.topology_revision):
                raise DynamicComponentContractError("Injection node lifecycle provenance does not match its stage input.")
            if not isclose(node.system_power_base_mva, base, rel_tol=1e-9, abs_tol=1e-12):
                raise DynamicComponentContractError("Injection node system MVA base does not match the stage input.")
        canonical = {
            "simulation_time": format(time, ".17g"), "project_id": project,
            "activation_generation": self.activation_generation, "topology_revision": self.topology_revision,
            "source_revision": revision, "system_power_base_mva": format(base, ".17g"),
            "nodes": [{
                "bus_id": node.bus_id,
                "current_system_pu": [format(node.current_system_pu.real, ".17g"), format(node.current_system_pu.imag, ".17g")],
                "system_voltage_base_kv": format(node.system_voltage_base_kv, ".17g"),
                "contributions": [(item.component_id, item.equipment_id, item.terminal_role, item.phase_sequence, item.conductor_ids, item.equipment_conductor_node_ids, item.bus_conductor_node_ids, item.bus_attachment_ids, item.sign_convention, format(item.system_power_base_mva, ".17g"), format(item.system_voltage_base_kv, ".17g")) for item in node.contributions],
            } for node in sorted(nodes, key=lambda item: item.bus_id)],
        }
        digest = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        if self.fingerprint and self.fingerprint != digest:
            raise DynamicComponentContractError("Injection input fingerprint does not match its canonical contents.")
        object.__setattr__(self, "simulation_time", time)
        object.__setattr__(self, "project_id", project)
        object.__setattr__(self, "source_revision", revision)
        object.__setattr__(self, "system_power_base_mva", base)
        object.__setattr__(self, "nodes", tuple(sorted(nodes, key=lambda item: item.bus_id)))
        object.__setattr__(self, "fingerprint", digest)


@dataclass(frozen=True, slots=True)
class DynamicComponentStageEvaluation:
    """One immutable component evaluation shared by algebraic and differential DAE equations."""

    injection_input: DynamicAlgebraicInjectionInput
    state_fingerprint: str
    component_contexts: Mapping[str, DynamicStageContext]
    component_evaluations: Mapping[str, DynamicComponentEvaluation]

    def __post_init__(self) -> None:
        if not isinstance(self.injection_input, DynamicAlgebraicInjectionInput):
            raise DynamicComponentContractError("Stage evaluation requires a typed algebraic injection input.")
        fingerprint = str(self.state_fingerprint).strip()
        if len(fingerprint) != 64 or any(char not in "0123456789abcdef" for char in fingerprint):
            raise DynamicComponentContractError("Stage evaluation requires a SHA-256 global-state fingerprint.")
        contexts = dict(self.component_contexts)
        evaluations = dict(self.component_evaluations)
        if not contexts or set(contexts) != set(evaluations):
            raise DynamicComponentContractError("Stage contexts and component evaluations must cover identical non-empty component identities.")
        for component_id, context in contexts.items():
            if not str(component_id).strip() or not isinstance(context, DynamicStageContext):
                raise DynamicComponentContractError("Stage context entries require exact component identities and typed contexts.")
            if not isinstance(evaluations[component_id], DynamicComponentEvaluation):
                raise DynamicComponentContractError("Stage evaluation entries must use DynamicComponentEvaluation.")
            if not isclose(context.simulation_time, self.injection_input.simulation_time, rel_tol=0.0, abs_tol=1e-12):
                raise DynamicComponentContractError("Component stage context time differs from its injection input.")
        if not self.injection_input.nodes and any(
            evaluation.terminal_outputs for evaluation in evaluations.values()
        ):
            raise DynamicComponentContractError(
                "A stage with physical terminal outputs must retain their typed network-injection aggregates."
            )
        voltage_maps = {tuple(sorted(context.terminal_voltages_pu.items())) for context in contexts.values()}
        if len(voltage_maps) != 1:
            raise DynamicComponentContractError("All component evaluations in one stage must use the same Bus-voltage iterate.")
        object.__setattr__(self, "state_fingerprint", fingerprint)
        object.__setattr__(self, "component_contexts", MappingProxyType(contexts))
        object.__setattr__(self, "component_evaluations", MappingProxyType(evaluations))


@dataclass(frozen=True, slots=True)
class DynamicControlComponentStageEvaluation:
    """One provenance-bound control-only component evaluation with no network injection.

    This contract is deliberately separate from DynamicComponentStageEvaluation:
    a governor or other control component may contribute differential outputs
    without publishing any physical conductor current.
    """

    simulation_time: float
    project_id: str
    activation_generation: int
    topology_revision: int
    system_power_base_mva: float
    state_fingerprint: str
    component_contexts: Mapping[str, DynamicStageContext]
    component_evaluations: Mapping[str, DynamicComponentEvaluation]

    def __post_init__(self) -> None:
        time = _finite(self.simulation_time, "simulation_time")
        project = str(self.project_id).strip()
        base = _finite(self.system_power_base_mva, "system_power_base_mva")
        fingerprint = str(self.state_fingerprint).strip()
        if not project:
            raise DynamicComponentContractError("Control stage project_id cannot be empty.")
        if isinstance(self.activation_generation, bool) or not isinstance(self.activation_generation, int) or self.activation_generation < 1:
            raise DynamicComponentContractError("Control stage activation_generation must be positive.")
        if isinstance(self.topology_revision, bool) or not isinstance(self.topology_revision, int) or self.topology_revision < 0:
            raise DynamicComponentContractError("Control stage topology_revision must be non-negative.")
        if base <= 0.0:
            raise DynamicComponentContractError("Control stage system MVA base must be positive.")
        if time < 0.0:
            raise DynamicComponentContractError("Control stage simulation_time cannot be negative.")
        if len(fingerprint) != 64 or any(char not in "0123456789abcdef" for char in fingerprint):
            raise DynamicComponentContractError("Control stage requires a SHA-256 global-state fingerprint.")
        contexts = dict(self.component_contexts)
        evaluations = dict(self.component_evaluations)
        if not contexts or set(contexts) != set(evaluations):
            raise DynamicComponentContractError("Control stage contexts and evaluations must cover identical non-empty component identities.")
        voltage_maps = set()
        for component_id, context in contexts.items():
            if not str(component_id).strip() or not isinstance(context, DynamicStageContext):
                raise DynamicComponentContractError("Control stage contexts require exact component identities and typed contexts.")
            if not isclose(context.simulation_time, time, rel_tol=0.0, abs_tol=1e-12):
                raise DynamicComponentContractError("Control stage context time does not match its stage time.")
            if context.topology_revision != self.topology_revision:
                raise DynamicComponentContractError("Control stage context topology revision does not match its stage provenance.")
            voltage_maps.add(tuple(sorted(context.terminal_voltages_pu.items())))
            evaluation = evaluations[component_id]
            if not isinstance(evaluation, DynamicComponentEvaluation):
                raise DynamicComponentContractError("Control stage evaluations must use DynamicComponentEvaluation.")
            if evaluation.terminal_outputs:
                raise DynamicComponentContractError("Control-only stages cannot publish electrical terminal outputs.")
            for output in evaluation.mechanical_power_outputs:
                if (
                    output.component_id != component_id
                    or output.project_id != project
                    or output.activation_generation != self.activation_generation
                    or output.topology_revision != self.topology_revision
                    or not isclose(output.simulation_time, time, rel_tol=0.0, abs_tol=1e-12)
                    or not isclose(output.system_power_base_mva, base, rel_tol=1e-9, abs_tol=1e-12)
                ):
                    raise DynamicComponentContractError("Control-stage mechanical-power output provenance/base does not match its stage.")
        if len(voltage_maps) != 1:
            raise DynamicComponentContractError("All control components in one stage must use the same exact Bus-voltage solution.")
        object.__setattr__(self, "simulation_time", time)
        object.__setattr__(self, "project_id", project)
        object.__setattr__(self, "system_power_base_mva", base)
        object.__setattr__(self, "state_fingerprint", fingerprint)
        object.__setattr__(self, "component_contexts", MappingProxyType(contexts))
        object.__setattr__(self, "component_evaluations", MappingProxyType(evaluations))


@dataclass(frozen=True, slots=True)
class DynamicAlgebraicInjectionResult:
    """Algebraic result bound to the exact component-injection input fingerprint."""

    input_fingerprint: str
    simulation_time: float
    topology_revision: int
    source_revision: tuple[int, int, int, int]
    accepted: bool
    status: str
    bus_voltages: Mapping[str, complex]
    normalized_residual: float | None
    residual_tolerance: float | None
    condition_number: float | None
    condition_limit: float | None
    diagnostics: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        fingerprint = str(self.input_fingerprint).strip()
        if len(fingerprint) != 64 or any(char not in "0123456789abcdef" for char in fingerprint):
            raise DynamicComponentContractError("Algebraic injection result requires a SHA-256 input fingerprint.")
        time = _finite(self.simulation_time, "simulation_time")
        if isinstance(self.topology_revision, bool) or not isinstance(self.topology_revision, int) or self.topology_revision < 0:
            raise DynamicComponentContractError("Algebraic injection result topology_revision must be non-negative.")
        revision = tuple(self.source_revision)
        if len(revision) != 4 or any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in revision) or revision[1] != self.topology_revision:
            raise DynamicComponentContractError("Algebraic injection result source revision must match its topology revision.")
        if self.status not in {"ACCEPTED", "REJECTED", "NON_CONVERGED", "SINGULAR", "ILL_CONDITIONED", "RESIDUAL_REJECTED", "NON_FINITE"}:
            raise DynamicComponentContractError("Unsupported algebraic injection result status.")
        if type(self.accepted) is not bool or self.accepted != (self.status == "ACCEPTED"):
            raise DynamicComponentContractError("Algebraic injection result acceptance must agree with status.")
        voltages = {str(key): complex(value) for key, value in self.bus_voltages.items()}
        if any(not key or not isfinite(value.real) or not isfinite(value.imag) for key, value in voltages.items()):
            raise DynamicComponentContractError("Algebraic injection result Bus voltages must have exact identities and finite values.")
        if self.accepted:
            required = (self.normalized_residual, self.residual_tolerance, self.condition_number, self.condition_limit)
            if any(value is None for value in required):
                raise DynamicComponentContractError("Accepted coupled results require residual and conditioning evidence.")
            values = tuple(float(value) for value in required)
            if any(not isfinite(value) for value in values) or values[0] < 0.0 or values[1] <= 0.0 or values[2] < 0.0 or values[3] <= 1.0:
                raise DynamicComponentContractError("Accepted coupled result residual and conditioning evidence must be finite and within valid domains.")
            if values[0] > values[1] or values[2] > values[3]:
                raise DynamicComponentContractError("Accepted coupled result exceeds residual or conditioning limits.")
        object.__setattr__(self, "input_fingerprint", fingerprint)
        object.__setattr__(self, "simulation_time", time)
        object.__setattr__(self, "source_revision", revision)
        object.__setattr__(self, "bus_voltages", MappingProxyType(voltages))
        object.__setattr__(self, "diagnostics", tuple(str(item) for item in self.diagnostics))


def build_dynamic_algebraic_injection_input(
    injections: Sequence[DynamicConductorCurrentInjection],
    *,
    simulation_time: float,
    project_id: str,
    activation_generation: int,
    topology_revision: int,
    source_revision: tuple[int, int, int, int],
    system_power_base_mva: float,
) -> DynamicAlgebraicInjectionInput:
    """Reduce physical ABC injections and aggregate only at exact Bus IDs."""
    physical = tuple(injections)
    if not physical:
        raise DynamicComponentContractError("Algebraic injection input requires at least one physical conductor contribution.")
    if any(not isinstance(item, DynamicConductorCurrentInjection) for item in physical):
        raise DynamicComponentContractError("Algebraic injection input accepts typed physical-conductor records only.")
    for item in physical:
        if (item.project_id, item.activation_generation, item.topology_revision) != (project_id, activation_generation, topology_revision):
            raise DynamicComponentContractError("Physical injection provenance does not match the requested DAE stage.")
        if not isclose(item.system_power_base_mva, system_power_base_mva, rel_tol=1e-9, abs_tol=1e-12):
            raise DynamicComponentContractError("Physical injection system MVA base does not match the prepared system.")
    positive = reduce_abc_conductor_injections_to_positive_sequence(physical)
    grouped: dict[str, list[DynamicPositiveSequenceCurrentInjection]] = {}
    for item in positive:
        grouped.setdefault(item.bus_id, []).append(item)
    nodes = []
    for bus_id, contributions in sorted(grouped.items()):
        bases = {(item.system_power_base_mva, item.system_voltage_base_kv) for item in contributions}
        if len(bases) != 1:
            raise DynamicComponentContractError(f"Contributions at Bus {bus_id!r} do not share compatible electrical bases.")
        power_base, voltage_base = next(iter(bases))
        nodes.append(DynamicAlgebraicInjectionNode(
            bus_id=bus_id,
            current_system_pu=sum((item.current_system_pu for item in contributions), 0j),
            contributions=tuple(contributions),
            project_id=project_id,
            activation_generation=activation_generation,
            topology_revision=topology_revision,
            system_power_base_mva=power_base,
            system_voltage_base_kv=voltage_base,
        ))
    return DynamicAlgebraicInjectionInput(
        simulation_time=simulation_time, project_id=project_id,
        activation_generation=activation_generation, topology_revision=topology_revision,
        source_revision=source_revision, system_power_base_mva=system_power_base_mva,
        nodes=tuple(nodes),
    )


__all__ = [
    "DYNAMIC_COMPONENT_CONTRACT_VERSION",
    "DynamicComponentContractError",
    "DynamicComponentIdentity",
    "DynamicStateDescriptor",
    "DynamicStageContext",
    "DynamicTerminalIdentity",
    "DynamicTerminalOutput",
    "DynamicMechanicalPowerOutput",
    "DynamicCurrentBaseConversion",
    "DynamicConductorCurrentInjection",
    "DynamicPositiveSequenceCurrentInjection",
    "DynamicAlgebraicInjectionNode",
    "DynamicAlgebraicInjectionInput",
    "DynamicComponentStageEvaluation",
    "DynamicControlComponentStageEvaluation",
    "DynamicAlgebraicInjectionResult",
    "build_dynamic_algebraic_injection_input",
    "reduce_abc_conductor_injections_to_positive_sequence",
    "convert_dynamic_terminal_current_to_system_pu",
    "map_positive_sequence_current_to_conductors",
    "DynamicComponentTerminalBinding",
    "DynamicComponentConductorBinding",
    "validate_component_conductor_bindings",
    "DynamicComponentEvaluation",
    "DynamicInitializationResult",
    "DynamicComponent",
    "validate_component_evaluation",
    "resolve_component_terminal_outputs",
    "validate_initialization",
]
