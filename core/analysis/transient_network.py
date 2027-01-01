# Author: Subhendu Mishra
"""Detached transient-network state and machine/network algebraic coupling."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
import cmath
import hashlib
import json
from types import MappingProxyType
from typing import Callable, Mapping

import numpy as np

from core.analysis.dynamic_initial_state import (
    CLASSICAL_SYNCHRONOUS_MACHINE_MODEL_TYPE,
    DynamicInitialState,
    DynamicInitialStatePreparation,
    DynamicMachineModelDefinition,
)
from core.analysis.dynamic_model_association import (
    DynamicMachineModelRegistry,
    DynamicComponentModelRegistry,
)
from core.analysis.transformer_model_applicability import TransformerModelApplicabilityManifest
from core.analysis.power_flow_preparation import (
    PreparedBranch,
    PreparedPowerFlow,
    PreparedShunt,
    PreparedTransformer,
)
from core.analysis.transient_fault import TransientFault
from core.numerical.ybus import YBusBuilder
from core.model.conductor import ConductorThermalEnvironment
from core.solver.dynamics.dae_solver import AlgebraicNetworkSolution
from core.solver.dynamics.machine_models import ClassicalSynchronousMachine
from core.solver.dynamics.component_contract import (
    DynamicComponentTerminalBinding,
    DynamicComponentConductorBinding,
    DynamicStageContext,
    DynamicComponentEvaluation,
    DynamicConductorCurrentInjection,
    DynamicAlgebraicInjectionInput,
    DynamicComponentStageEvaluation,
    DynamicControlComponentStageEvaluation,
    DynamicAlgebraicInjectionResult,
    build_dynamic_algebraic_injection_input,
    DynamicInitializationResult,
    convert_dynamic_terminal_current_to_system_pu,
    map_positive_sequence_current_to_conductors,
    resolve_component_terminal_outputs,
    validate_component_conductor_bindings,
)
from core.solver.dynamics.multimachine import MultiMachineSystem
from core.solver.dynamics.dynamic_component_factory import DynamicComponentModelFactoryRegistry
from core.solver.power_flow.result import PowerFlowResult
from core.analysis.transient_scenario import (
    PowerFlowOperatingPointSnapshot,
    TransientEventScenario,
    TransientEventScenarioItem,
)


def _build_classical_synchronous_machine(
    definition: DynamicMachineModelDefinition,
    initial_state: DynamicInitialState,
) -> ClassicalSynchronousMachine:
    """Construct the solver implementation explicitly registered for the classical model identity."""
    return ClassicalSynchronousMachine(
        definition.machine_id,
        definition.bus_id,
        H=definition.parameters.H,
        Xd_prime=definition.parameters.Xd_prime,
        D=definition.parameters.D,
        Efd=definition.parameters.Efd,
        initial_delta=initial_state.rotor_angle,
        initial_omega=initial_state.speed_deviation,
    )


# New dynamic model identities must be added here with an explicit solver
# factory; unknown persisted identities are rejected before any machine exists.
_TRANSIENT_MACHINE_MODEL_FACTORIES: Mapping[
    str, Callable[[DynamicMachineModelDefinition, DynamicInitialState], ClassicalSynchronousMachine]
] = MappingProxyType({
    CLASSICAL_SYNCHRONOUS_MACHINE_MODEL_TYPE: _build_classical_synchronous_machine,
})


@dataclass(frozen=True, slots=True)
class DetachedTransientNetworkState:
    """Immutable passive/network switching snapshot owned by one study run."""

    bus_ids: tuple[str, ...]
    branches: tuple[PreparedBranch, ...] = ()
    transformers: tuple[PreparedTransformer, ...] = ()
    transformer_applicability: tuple[TransformerModelApplicabilityManifest, ...] = ()
    shunts: tuple[PreparedShunt, ...] = ()
    breaker_states: Mapping[str, bool] = MappingProxyType({})
    switch_available_states: Mapping[str, bool] = MappingProxyType({})
    switch_connections: Mapping[str, tuple[str, str]] = MappingProxyType({})
    equipment_states: Mapping[str, bool] = MappingProxyType({})
    machine_connection_paths: Mapping[str, tuple[str, ...]] = MappingProxyType({})
    machine_rotor_policies: Mapping[str, str] = MappingProxyType({})
    machine_base_mva: Mapping[str, float] = MappingProxyType({})
    nominal_frequency_hz: float | None = None
    project_id: str | None = None
    activation_generation: int | None = None
    source_revision: tuple[int, int, int, int] | None = None
    active_fault: object | None = None
    topology_revision: int | None = None
    component_terminal_bindings: tuple[DynamicComponentTerminalBinding, ...] = ()
    component_conductor_bindings: tuple[DynamicComponentConductorBinding, ...] = ()

    def __post_init__(self) -> None:
        bus_ids = tuple(str(bus_id) for bus_id in self.bus_ids)
        if not bus_ids or len(set(bus_ids)) != len(bus_ids):
            raise ValueError("Transient network requires unique bus IDs.")
        object.__setattr__(self, "bus_ids", bus_ids)
        object.__setattr__(self, "branches", tuple(self.branches))
        object.__setattr__(self, "transformers", tuple(self.transformers))
        manifests = tuple(self.transformer_applicability)
        if any(not isinstance(item, TransformerModelApplicabilityManifest) for item in manifests):
            raise TypeError("Detached transient Transformer applicability entries must be typed manifests.")
        manifest_ids = tuple(item.equipment_id for item in manifests)
        if len(manifest_ids) != len(set(manifest_ids)):
            raise ValueError("Detached transient Transformer applicability identities must be unique.")
        if manifests and set(manifest_ids) != {item.branch_id for item in self.transformers}:
            raise ValueError("Detached transient Transformer applicability must cover exactly its Transformer branch identities.")
        if manifests:
            prepared_by_id = {item.branch_id: item.applicability_manifest for item in self.transformers}
            for manifest in manifests:
                prepared_manifest = prepared_by_id[manifest.equipment_id]
                if prepared_manifest is None or (
                    prepared_manifest.source_configuration_fingerprint
                    != manifest.source_configuration_fingerprint
                    or prepared_manifest.source_revision != manifest.source_revision
                ):
                    raise ValueError(
                        f"Detached transient Transformer applicability for {manifest.equipment_id!r} "
                        "does not match the prepared Power Flow source snapshot."
                    )
        object.__setattr__(self, "transformer_applicability", manifests)
        object.__setattr__(self, "shunts", tuple(self.shunts))
        bindings = tuple(self.component_terminal_bindings)
        if any(not isinstance(item, DynamicComponentTerminalBinding) for item in bindings):
            raise TypeError("Detached component terminal bindings must use the immutable typed contract.")
        binding_keys = tuple((item.component_id, item.terminal_role) for item in bindings)
        if len(binding_keys) != len(set(binding_keys)):
            raise ValueError("Detached component terminal bindings must have unique component/terminal identities.")
        binding_source_topology_revision = (
            self.source_revision[1]
            if self.source_revision is not None and len(self.source_revision) == 4
            else self.topology_revision
        )
        for binding in bindings:
            if binding.project_id != self.project_id or binding.activation_generation != self.activation_generation:
                raise ValueError("Detached component terminal binding project/activation provenance is stale.")
            if binding_source_topology_revision is not None and binding.topology_revision != binding_source_topology_revision:
                raise ValueError("Detached component terminal binding source-topology revision is stale.")
            if binding.bus_id not in bus_ids:
                raise ValueError(f"Detached component terminal binding references unknown Bus {binding.bus_id!r}.")
        object.__setattr__(self, "component_terminal_bindings", bindings)
        conductor_bindings = tuple(self.component_conductor_bindings)
        if any(not isinstance(item, DynamicComponentConductorBinding) for item in conductor_bindings):
            raise TypeError("Detached component conductor bindings must use the immutable typed contract.")
        conductor_keys = tuple(
            (item.component_id, item.terminal_role, item.conductor_role)
            for item in conductor_bindings
        )
        if len(conductor_keys) != len(set(conductor_keys)):
            raise ValueError("Detached component conductor bindings must have unique component/terminal/conductor identities.")
        if len({item.bus_conductor_node_id for item in conductor_bindings}) != len(conductor_bindings):
            raise ValueError("Detached component conductor bindings cannot reuse a Bus conductor node.")
        for binding in conductor_bindings:
            if binding.project_id != self.project_id or binding.activation_generation != self.activation_generation:
                raise ValueError("Detached component conductor binding project/activation provenance is stale.")
            if binding_source_topology_revision is not None and binding.topology_revision != binding_source_topology_revision:
                raise ValueError("Detached component conductor binding source-topology revision is stale.")
            if binding.bus_id not in bus_ids:
                raise ValueError(f"Detached component conductor binding references unknown Bus {binding.bus_id!r}.")
        object.__setattr__(self, "component_conductor_bindings", conductor_bindings)
        if any(type(value) is not bool for value in self.breaker_states.values()):
            raise TypeError("Detached transient breaker states must be explicit bool values.")
        if any(type(value) is not bool for value in self.switch_available_states.values()):
            raise TypeError("Detached transient switch-availability states must be explicit bool values.")
        breaker_states = {str(k): v for k, v in self.breaker_states.items()}
        switch_available_states = {str(k): v for k, v in self.switch_available_states.items()}
        switch_connections = {}
        for switch_id, raw_buses in self.switch_connections.items():
            if isinstance(raw_buses, (str, bytes)):
                raise TypeError(f"Switch '{switch_id}' connection must contain two Bus IDs.")
            buses = tuple(str(item).strip() for item in raw_buses)
            if len(buses) != 2 or any(not item for item in buses) or buses[0] == buses[1]:
                raise ValueError(f"Switch '{switch_id}' must connect exactly two distinct Bus IDs.")
            if any(bus_id not in bus_ids for bus_id in buses):
                raise ValueError(f"Switch '{switch_id}' references a Bus outside the detached transient snapshot.")
            switch_connections[str(switch_id)] = buses
        if set(switch_connections) != set(breaker_states) or set(switch_connections) != set(switch_available_states):
            raise ValueError(
                "Detached transient switch connections, conduction states and availability states "
                "must cover exactly the same canonical switching-equipment identities."
            )
        equipment_states = {str(k): bool(v) for k, v in self.equipment_states.items()}
        paths = {}
        for machine_id, raw_path in self.machine_connection_paths.items():
            key = str(machine_id).strip()
            if isinstance(raw_path, (str, bytes)):
                raise TypeError(f"Machine '{key}' connection path must be an ordered sequence of switch IDs.")
            path = tuple(str(item).strip() for item in raw_path)
            if not key or not path or any(not item for item in path):
                raise ValueError(f"Machine '{key or machine_id}' requires a non-empty explicit switching path.")
            if len(path) != len(set(path)):
                raise ValueError(f"Machine '{key}' connection path contains duplicate switching equipment IDs.")
            missing = tuple(item for item in path if item not in breaker_states)
            unavailable_missing = tuple(item for item in path if item not in switch_available_states)
            if missing or unavailable_missing:
                raise ValueError(
                    f"Machine '{key}' connection path has incomplete captured switch state; "
                    f"missing_conduction={missing!r}, missing_availability={unavailable_missing!r}."
                )
            paths[key] = path
        policies = {str(k): str(v) for k, v in self.machine_rotor_policies.items()}
        if set(policies) != set(paths):
            raise ValueError("Machine rotor-disconnection policies must cover exactly the machine connection-path identities.")
        for machine_id, policy in policies.items():
            if policy != "continue_with_zero_electrical_power":
                raise ValueError(f"Machine '{machine_id}' has unsupported disconnected rotor policy {policy!r}.")
        if not isinstance(self.machine_base_mva, Mapping):
            raise TypeError("machine_base_mva must be a mapping.")
        machine_bases: dict[str, float] = {}
        for machine_id, raw_base in self.machine_base_mva.items():
            key = str(machine_id).strip()
            if not key or key not in paths:
                raise ValueError(f"Machine MVA base references unknown dynamic machine '{key or machine_id}'.")
            if isinstance(raw_base, bool):
                raise TypeError(f"Machine '{key}' MVA base must be numeric.")
            base = float(raw_base)
            if not np.isfinite(base) or base <= 0.0:
                raise ValueError(f"Machine '{key}' MVA base must be positive and finite.")
            machine_bases[key] = base
        object.__setattr__(self, "breaker_states", MappingProxyType(breaker_states))
        object.__setattr__(self, "switch_available_states", MappingProxyType(switch_available_states))
        object.__setattr__(self, "switch_connections", MappingProxyType(switch_connections))
        object.__setattr__(self, "equipment_states", MappingProxyType(equipment_states))
        object.__setattr__(self, "machine_connection_paths", MappingProxyType(paths))
        object.__setattr__(self, "machine_rotor_policies", MappingProxyType(policies))
        # Component conductor identities belong to the generic dynamic-component
        # registry, not the synchronous-machine switching-path map. Validate each
        # complete conductor group below without conflating those two registries.
        for component_id in sorted({item.component_id for item in self.component_conductor_bindings}):
            validate_component_conductor_bindings(
                component_id,
                tuple(item for item in self.component_conductor_bindings if item.component_id == component_id),
                project_id=str(self.project_id or ""),
                activation_generation=int(self.activation_generation or 0),
                topology_revision=int(binding_source_topology_revision if binding_source_topology_revision is not None else -1),
            )
        object.__setattr__(self, "machine_base_mva", MappingProxyType(machine_bases))
        nominal_frequency = self.nominal_frequency_hz
        if nominal_frequency is not None:
            if isinstance(nominal_frequency, bool):
                raise TypeError("Transient nominal_frequency_hz must be numeric or None.")
            nominal_frequency = float(nominal_frequency)
            if not np.isfinite(nominal_frequency) or nominal_frequency <= 0.0:
                raise ValueError("Transient nominal_frequency_hz must be positive and finite.")
        object.__setattr__(self, "nominal_frequency_hz", nominal_frequency)
        if self.project_id is not None and (not isinstance(self.project_id, str) or not self.project_id.strip()):
            raise ValueError("Detached transient project_id must be non-empty when supplied.")
        if self.activation_generation is not None and (
            isinstance(self.activation_generation, bool)
            or not isinstance(self.activation_generation, int)
            or self.activation_generation < 1
        ):
            raise ValueError("Detached transient activation_generation must be a positive integer.")
        if self.source_revision is not None and (
            len(self.source_revision) != 4
            or any(not isinstance(value, int) or isinstance(value, bool) or value < 0 for value in self.source_revision)
        ):
            raise ValueError("Detached transient source_revision must contain four non-negative revision integers.")
        if self.project_id is not None:
            object.__setattr__(self, "project_id", self.project_id.strip())
        if self.source_revision is not None:
            object.__setattr__(self, "source_revision", tuple(self.source_revision))

    def is_element_conducting(self, element_id: str, default: bool = True) -> bool:
        return self.equipment_states.get(str(element_id), default)

    def is_machine_connected(self, machine_id: str) -> bool:
        key = str(machine_id)
        try:
            path = self.machine_connection_paths[key]
        except KeyError as exc:
            raise ValueError(f"Dynamic machine '{key}' has no validated detached connection path.") from exc
        # Fail closed if a state key disappears from a detached event view.
        return all(self.breaker_states.get(item, False) and self.switch_available_states.get(item, False) for item in path)


@dataclass(frozen=True, slots=True)
class PreparedTransientStability:
    """Complete detached input bundle for one transient-stability execution."""

    network: DetachedTransientNetworkState
    project_id: str
    activation_generation: int
    source_revision: tuple[int, int, int, int]
    machines: tuple[ClassicalSynchronousMachine, ...]
    mechanical_powers: Mapping[str, float]
    initial_state: tuple[float, ...]
    model_types: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    base_mva: float | None = None
    bus_voltage_bases_kv: Mapping[str, float] = field(default_factory=lambda: MappingProxyType({}))
    nominal_frequency_hz: float | None = None
    canonical_topology_fingerprint: str | None = None
    power_flow_operating_point: Mapping[str, object] = field(default_factory=lambda: MappingProxyType({}))
    event_scenario: Mapping[str, object] = field(default_factory=lambda: MappingProxyType({}))
    thermal_environment: ConductorThermalEnvironment | None = None
    dynamic_components: tuple[object, ...] = ()
    dynamic_component_initializations: Mapping[str, DynamicInitializationResult] = field(
        default_factory=lambda: MappingProxyType({})
    )
    dynamic_component_associations: tuple[object, ...] = ()
    dynamic_system: MultiMachineSystem = field(init=False, repr=False, compare=False)
    combined_initial_state: tuple[float, ...] = field(init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.project_id, str) or not self.project_id.strip():
            raise ValueError("project_id must be a non-empty string.")
        if not isinstance(self.activation_generation, int) or isinstance(self.activation_generation, bool) or self.activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        if len(self.source_revision) != 4 or any(not isinstance(value, int) or isinstance(value, bool) or value < 0 for value in self.source_revision):
            raise ValueError("source_revision must contain four non-negative revision integers.")
        object.__setattr__(self, "project_id", self.project_id.strip())
        object.__setattr__(self, "source_revision", tuple(self.source_revision))
        object.__setattr__(self, "machines", tuple(self.machines))
        object.__setattr__(self, "mechanical_powers", MappingProxyType({str(k): float(v) for k, v in self.mechanical_powers.items()}))
        model_types = {str(key): str(value).strip() for key, value in self.model_types.items()}
        if any(not value for value in model_types.values()):
            raise ValueError("Prepared transient declared model types must be non-empty.")
        object.__setattr__(self, "model_types", MappingProxyType(model_types))
        if self.base_mva is not None:
            base_mva = float(self.base_mva)
            if not np.isfinite(base_mva) or base_mva <= 0.0:
                raise ValueError("Prepared transient base MVA must be positive and finite.")
            object.__setattr__(self, "base_mva", base_mva)
        voltage_bases = {str(key): float(value) for key, value in self.bus_voltage_bases_kv.items()}
        if voltage_bases and set(voltage_bases) != set(self.network.bus_ids):
            raise ValueError("Prepared transient voltage bases must cover the detached network Bus identities exactly.")
        if any(not np.isfinite(value) or value <= 0.0 for value in voltage_bases.values()):
            raise ValueError("Prepared transient voltage bases must be positive and finite.")
        object.__setattr__(self, "bus_voltage_bases_kv", MappingProxyType(voltage_bases))
        if self.nominal_frequency_hz is not None:
            frequency = float(self.nominal_frequency_hz)
            if not np.isfinite(frequency) or frequency <= 0.0:
                raise ValueError("Prepared transient nominal frequency must be positive and finite.")
            object.__setattr__(self, "nominal_frequency_hz", frequency)
        if self.canonical_topology_fingerprint is not None:
            fingerprint = str(self.canonical_topology_fingerprint).strip()
            if len(fingerprint) != 64 or any(character not in "0123456789abcdef" for character in fingerprint):
                raise ValueError("Prepared canonical topology fingerprint must be a lowercase SHA-256 digest.")
            object.__setattr__(self, "canonical_topology_fingerprint", fingerprint)
        object.__setattr__(self, "initial_state", tuple(float(v) for v in self.initial_state))
        if self.thermal_environment is not None and not isinstance(self.thermal_environment, ConductorThermalEnvironment):
            raise TypeError("Prepared transient thermal_environment must be ConductorThermalEnvironment or None.")
        if not isinstance(self.power_flow_operating_point, Mapping) or not isinstance(self.event_scenario, Mapping):
            raise TypeError("Prepared transient operating-point and event-scenario manifests must be mappings.")
        object.__setattr__(self, "power_flow_operating_point", MappingProxyType(dict(self.power_flow_operating_point)))
        object.__setattr__(self, "event_scenario", MappingProxyType(dict(self.event_scenario)))
        dynamic_components = tuple(self.dynamic_components)
        # A DAE run currently selects one component-stage contract for the whole
        # registered component set. Mixing injection-producing and control-only
        # components would route one class through the wrong contract and either
        # fabricate electrical injection or fail after the study has started.
        # Reject the mixed composition at preparation, before solver construction.
        component_stage_modes = {
            bool(getattr(component, "control_only_stage", False))
            for component in dynamic_components
        }
        if len(component_stage_modes) > 1:
            raise ValueError(
                "Transient Stability cannot yet compose control-only and "
                "electrical-injection dynamic components in one DAE run. "
                "Separate stage contracts are supported individually; mixed "
                "composition is refused until a unified stage contract is implemented."
            )
        initializations = dict(self.dynamic_component_initializations)
        component_ids = tuple(
            str(getattr(getattr(item, "identity", None), "component_id", ""))
            for item in dynamic_components
        )
        if len(component_ids) != len(set(component_ids)) or set(initializations) != set(component_ids):
            if dynamic_components or initializations:
                raise ValueError("Prepared dynamic components and initialization records must have identical unique identities.")
        if not all(isinstance(item, DynamicInitializationResult) for item in initializations.values()):
            raise TypeError("Prepared dynamic component initializations must use DynamicInitializationResult.")
        for component in dynamic_components:
            identity = component.identity
            descriptors = tuple(component.state_descriptors)
            if len(initializations[identity.component_id].state) != len(descriptors):
                raise ValueError("Prepared dynamic component state dimensions must match its declared descriptors.")
        associations = tuple(self.dynamic_component_associations)
        association_ids = tuple(str(getattr(item, "component_id", "")) for item in associations)
        if len(association_ids) != len(set(association_ids)) or set(association_ids) != set(component_ids):
            if associations or dynamic_components:
                raise ValueError("Prepared dynamic component associations, instances and initialization records must have identical unique identities.")
        for association in associations:
            if (
                getattr(association, "project_id", None) != self.project_id
                or getattr(association, "activation_generation", None) != self.activation_generation
            ):
                raise ValueError("Prepared dynamic component association project/activation provenance is stale.")
        object.__setattr__(self, "dynamic_components", dynamic_components)
        object.__setattr__(self, "dynamic_component_initializations", MappingProxyType(initializations))
        object.__setattr__(self, "dynamic_component_associations", associations)
        if self.network.project_id != self.project_id:
            raise ValueError("Detached transient Network project identity does not match PreparedTransientStability.")
        if self.network.activation_generation != self.activation_generation:
            raise ValueError("Detached transient Network activation generation does not match PreparedTransientStability.")
        # Register the already-constructed, equilibrium-validated components
        # into one deterministic system owned by this exact prepared snapshot.
        dynamic_system = MultiMachineSystem(
            self.machines,
            components=dynamic_components,
        )
        machine_state_vector = np.asarray(self.initial_state, dtype=float)
        expected_machine_state_size = sum(
            entry.size for entry in dynamic_system.state_layout
        )
        if machine_state_vector.ndim != 1 or machine_state_vector.size != expected_machine_state_size:
            raise ValueError(
                "Prepared synchronous-machine initial state does not match the registered machine layout."
            )
        machine_states = {
            machine.machine_id: machine_state_vector[
                state_slice.start:state_slice.stop
            ].copy()
            for machine, state_slice in zip(
                dynamic_system.machines,
                dynamic_system.state_layout,
            )
        }
        component_states = {
            component_id: tuple(initializations[component_id].state)
            for component_id in dynamic_system.component_state_layout.component_ids
        } if dynamic_components else None
        try:
            combined_state = dynamic_system.pack_states(
                machine_states,
                component_states,
            )
        except Exception as exc:
            raise ValueError(
                f"Prepared dynamic system rejected its captured initial state: {exc}"
            ) from exc
        if combined_state.size != dynamic_system.state_size or not np.all(np.isfinite(combined_state)):
            raise ValueError("Prepared combined dynamic initial state is dimensionally invalid or non-finite.")
        object.__setattr__(self, "dynamic_system", dynamic_system)
        object.__setattr__(
            self,
            "combined_initial_state",
            tuple(float(value) for value in combined_state),
        )
        if self.network.source_revision != self.source_revision:
            raise ValueError("Detached transient Network source revision does not match PreparedTransientStability.")
        if self.network.topology_revision != self.source_revision[1]:
            raise ValueError("Detached transient Network topology revision does not match its source revision.")
        machine_ids = tuple(machine.machine_id for machine in self.machines)
        if len(machine_ids) != len(set(machine_ids)):
            raise ValueError("Prepared transient machine identities must be unique.")
        if set(machine_ids) != set(self.network.machine_connection_paths):
            raise ValueError(
                "Prepared transient machine identities must match the validated detached connection-path identities."
            )
        if set(machine_ids) != set(self.mechanical_powers):
            raise ValueError("Prepared transient mechanical-power identities must match its machine identities.")
        if self.model_types and set(machine_ids) != set(self.model_types):
            raise ValueError("Prepared transient declared model types must match its machine identities.")
        transformer_ids = {item.branch_id for item in self.network.transformers}
        applicability_ids = {item.equipment_id for item in self.network.transformer_applicability}
        if transformer_ids != applicability_ids:
            raise ValueError(
                "Prepared transient Transformer applicability manifests must cover every detached Transformer exactly."
            )
        if self.network.transformers:
            operating_point_revision = tuple(self.power_flow_operating_point.get("source_revision", ()))
            if len(operating_point_revision) != 4 or any(
                isinstance(value, bool) or not isinstance(value, int) or value < 0
                for value in operating_point_revision
            ):
                raise ValueError("Prepared transient Power Flow operating-point provenance lacks its exact source revision.")
            if any(
                item.source_revision != operating_point_revision
                for item in self.network.transformer_applicability
            ):
                raise ValueError(
                    "Prepared transient Transformer applicability must bind the exact Power Flow source revision."
                )

    def component_stage_context(
        self,
        component_id: str,
        state: np.ndarray,
        simulation_time: float,
        bus_voltages_pu: Mapping[str, complex],
    ) -> DynamicStageContext:
        """Build one DAE-stage context from this prepared snapshot's exact Core bindings.

        The complete Bus-voltage map remains the solver-facing voltage channel;
        exact equipment-terminal-to-Bus identity and its voltage base are carried
        separately so a component cannot infer a connection from labels or order.
        """
        identity = str(component_id).strip()
        if not identity:
            raise ValueError("Dynamic component stage context requires an exact component identity.")
        if identity not in {item.identity.component_id for item in self.dynamic_components}:
            raise ValueError(f"Dynamic component {identity!r} is not part of this prepared study.")
        state_vector = self.dynamic_system.validate_global_state(state)
        if state_vector.ndim != 1 or state_vector.size != self.dynamic_system.state_size or not np.all(np.isfinite(state_vector)):
            raise ValueError("Dynamic component stage state does not match the prepared global state layout.")
        stage_time = float(simulation_time)
        if not np.isfinite(stage_time):
            raise ValueError("Dynamic component stage time must be finite.")
        voltages = {str(bus_id): complex(value) for bus_id, value in bus_voltages_pu.items()}
        if set(voltages) != set(self.network.bus_ids):
            raise ValueError("Dynamic component stage voltages must cover the exact detached Network Bus identities.")
        if any(not np.isfinite(value.real) or not np.isfinite(value.imag) for value in voltages.values()):
            raise ValueError("Dynamic component stage contains a non-finite Bus voltage.")
        bindings = tuple(
            item for item in self.network.component_terminal_bindings
            if item.component_id == identity
        )
        if len(bindings) != 1:
            raise ValueError(
                f"Dynamic component {identity!r} requires exactly one captured canonical Core terminal-to-Bus binding; found {len(bindings)}."
            )
        binding = bindings[0]
        if (
            binding.project_id != self.project_id
            or binding.activation_generation != self.activation_generation
            or binding.topology_revision != self.source_revision[1]
            or binding.bus_id not in self.network.bus_ids
        ):
            raise ValueError("Dynamic component terminal binding is stale or outside the prepared project/topology scope.")
        if binding.bus_id not in voltages:
            raise ValueError("Dynamic component terminal Bus has no voltage in this DAE stage.")
        voltage_base = self.bus_voltage_bases_kv.get(binding.bus_id)
        if voltage_base is None or not np.isfinite(voltage_base) or voltage_base <= 0.0:
            raise ValueError("Dynamic component terminal Bus has no explicit positive voltage base in the prepared snapshot.")
        terminal_key = json.dumps(
            [binding.equipment_id, binding.terminal_role],
            separators=(",", ":"),
        )
        initialization = self.dynamic_component_initializations.get(identity)
        if initialization is None:
            raise ValueError(
                f"Dynamic component {identity!r} has no captured Power Flow initialization provenance."
            )
        rated_voltage_text = initialization.provenance.get("equipment_rated_voltage_kv", "")
        try:
            equipment_rated_voltage_kv = float(rated_voltage_text)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Dynamic component {identity!r} lacks its exact Core equipment rated-voltage provenance."
            ) from exc
        if not np.isfinite(equipment_rated_voltage_kv) or equipment_rated_voltage_kv <= 0.0:
            raise ValueError(
                f"Dynamic component {identity!r} has invalid Core equipment rated-voltage provenance."
            )
        provenance = {
            "project_id": self.project_id,
            "activation_generation": str(self.activation_generation),
            "topology_revision": str(self.source_revision[1]),
            "source_revision": json.dumps(self.source_revision, separators=(",", ":")),
            "component_id": identity,
            "equipment_id": binding.equipment_id,
            "equipment_type": binding.equipment_type,
            "terminal_role": binding.terminal_role,
            "bus_id": binding.bus_id,
            "voltage_base_kv": format(voltage_base, ".17g"),
            "equipment_rated_voltage_kv": format(equipment_rated_voltage_kv, ".17g"),
        }
        association = next(
            (item for item in self.dynamic_component_associations if item.component_id == identity),
            None,
        )
        if association is None:
            raise ValueError(f"Dynamic component {identity!r} has no persisted model association.")
        if (
            association.component_id != identity
            or association.equipment_id != binding.equipment_id
            or association.project_id != self.project_id
            or association.activation_generation != self.activation_generation
        ):
            raise ValueError(
                "Dynamic component association identity, Core equipment, project or activation "
                "does not match the captured DAE terminal binding."
            )
        component = next(
            (item for item in self.dynamic_components if item.identity.component_id == identity),
            None,
        )
        if component is None or component.identity != association.identity:
            raise ValueError(
                "Dynamic component model identity/version does not match its persisted association."
            )
        configuration = association.configuration
        if configuration.get("bus_id") != binding.bus_id:
            raise ValueError("Dynamic component configured Bus does not match its captured Core terminal binding.")
        external_inputs = {}
        if "mechanical_power_pu" in configuration:
            external_inputs["mechanical_power"] = float(configuration["mechanical_power_pu"])
        if association.model_id == "PSS_E_GGOV1":
            machine_states = self.dynamic_system.unpack_states(state_vector)
            machine = next(
                (item for item in self.machines if item.machine_id == str(configuration.get("machine_id", ""))),
                None,
            )
            if machine is None or not isinstance(machine, ClassicalSynchronousMachine):
                raise ValueError("GGOV1 requires its exact registered classical synchronous machine.")
            machine_state = machine_states[machine.machine_id]
            if machine_state.size != 2:
                raise ValueError("GGOV1 requires the canonical classical [delta, omega] machine state.")
            turbine_rating_mw = float(configuration["turbine_rating_mw"])
            machine_base_mva = float(initialization.provenance.get("equipment_rated_power_mva", "nan"))
            if not np.isfinite(machine_base_mva) or machine_base_mva <= 0.0:
                raise ValueError("GGOV1 requires the exact Core machine nameplate MVA base.")
            electrical_power_machine_pu = machine.electrical_power(
                machine_state,
                voltages[binding.bus_id],
                time=stage_time,
            )
            external_inputs["electrical_power_pu"] = (
                float(electrical_power_machine_pu) * machine_base_mva / turbine_rating_mw
            )
            external_inputs["speed_deviation_pu"] = float(machine_state[1])
            for input_name in ("power_reference_pu", "supervisory_power_setpoint_pu"):
                if input_name not in configuration:
                    raise ValueError(f"GGOV1 configuration requires explicit {input_name}.")
                external_inputs[input_name] = float(configuration[input_name])
        # GGOV1's machine and terminal references are explicit persisted
        # configuration. They are never inferred from display labels or
        # neighboring equipment; the exact Core association is checked here.
        if association.model_id == "PSS_E_GGOV1":
            if configuration.get("machine_id") != binding.equipment_id:
                raise ValueError("GGOV1 machine_id must equal the exact Core equipment identity owning its bound terminal.")
            if configuration.get("terminal_role") != binding.terminal_role:
                raise ValueError("GGOV1 terminal_role must equal the exact canonical Core terminal role.")
            turbine_rating_mw = configuration.get("turbine_rating_mw")
            if isinstance(turbine_rating_mw, bool) or not isinstance(turbine_rating_mw, (int, float)) or not np.isfinite(turbine_rating_mw) or float(turbine_rating_mw) <= 0.0:
                raise ValueError("GGOV1 requires an explicit positive finite turbine_rating_mw.")
            provenance["terminal_id"] = terminal_key
            provenance["turbine_rating_mw"] = format(float(turbine_rating_mw), ".17g")
        if self.base_mva is not None:
            provenance["system_power_base_mva"] = format(float(self.base_mva), ".17g")
        provenance["phase_sequence"] = str(configuration.get("phase_sequence", ""))
        provenance["equipment_rated_power_mva"] = str(configuration.get("power_base_mva", ""))
        return DynamicStageContext(
            simulation_time=stage_time,
            terminal_voltages_pu=voltages,
            external_inputs_pu=external_inputs,
            topology_revision=self.source_revision[1],
            provenance=provenance,
            terminal_bus_ids={terminal_key: binding.bus_id},
            terminal_voltage_bases_kv={terminal_key: voltage_base},
        )

    def component_current_injections(
        self,
        component_id: str,
        evaluation: DynamicComponentEvaluation,
    ) -> tuple[DynamicConductorCurrentInjection, ...]:
        """Resolve one component evaluation into exact, base-audited ABC injections.

        The returned records are detached physical-conductor contributions.
        They must pass through build_algebraic_injection_input() before they can
        enter the positive-sequence network solver.
        """
        identity = str(component_id).strip()
        if not identity or not isinstance(evaluation, DynamicComponentEvaluation):
            raise ValueError("An exact component identity and typed DynamicComponentEvaluation are required.")
        if identity not in {item.identity.component_id for item in self.dynamic_components}:
            raise ValueError(f"Dynamic component {identity!r} is not part of this prepared study.")
        if not evaluation.terminal_outputs:
            raise ValueError(f"Dynamic component {identity!r} produced no terminal-current outputs.")
        if self.base_mva is None or not np.isfinite(self.base_mva) or self.base_mva <= 0.0:
            raise ValueError("Physical conductor current mapping requires the prepared system MVA base.")
        resolved = resolve_component_terminal_outputs(
            identity,
            evaluation.terminal_outputs,
            self.network.component_terminal_bindings,
        )
        injections: list[DynamicConductorCurrentInjection] = []
        for output, terminal_binding in resolved:
            if (
                terminal_binding.project_id != self.project_id
                or terminal_binding.activation_generation != self.activation_generation
                or terminal_binding.topology_revision != self.source_revision[1]
            ):
                raise ValueError("Dynamic terminal binding is stale or outside the prepared project/topology scope.")
            system_voltage_base = self.bus_voltage_bases_kv.get(terminal_binding.bus_id)
            if system_voltage_base is None or not np.isfinite(system_voltage_base) or system_voltage_base <= 0.0:
                raise ValueError(f"Dynamic terminal Bus {terminal_binding.bus_id!r} has no explicit system voltage base.")
            conductor_bindings = tuple(
                item for item in self.network.component_conductor_bindings
                if item.component_id == identity
                and item.terminal_identity == terminal_binding.terminal_identity
            )
            if any(
                item.bus_id != terminal_binding.bus_id
                or item.project_id != self.project_id
                or item.activation_generation != self.activation_generation
                or item.topology_revision != self.source_revision[1]
                for item in conductor_bindings
            ):
                raise ValueError("Physical conductor bindings do not match the exact captured terminal Bus and lifecycle provenance.")
            conversion = convert_dynamic_terminal_current_to_system_pu(
                output,
                system_power_base_mva=self.base_mva,
                system_voltage_base_kv=system_voltage_base,
            )
            injections.extend(map_positive_sequence_current_to_conductors(
                identity,
                output,
                conversion,
                conductor_bindings,
            ))
        keys = tuple((item.bus_conductor_node_id, item.bus_attachment_id) for item in injections)
        if len(keys) != len(set(keys)):
            raise ValueError("Dynamic component evaluation produced duplicate physical Bus-conductor injections.")
        return tuple(injections)

    def build_algebraic_injection_input(
        self,
        injections: tuple[DynamicConductorCurrentInjection, ...],
        *,
        simulation_time: float,
    ) -> DynamicAlgebraicInjectionInput:
        """Create a provenance-bound, exact-Bus aggregate for one DAE stage.

        The resulting typed input is consumed by TransientNetworkSolver.solve().
        The DAE coordinator must still construct it from the component evaluations
        at the same stage and iterate the voltage/current coupling to convergence.
        """
        if self.base_mva is None or not np.isfinite(self.base_mva) or self.base_mva <= 0.0:
            raise ValueError("Algebraic injection aggregation requires the prepared system MVA base.")
        allowed_components = {item.identity.component_id for item in self.dynamic_components}
        captured = {
            (item.component_id, item.equipment_id, item.terminal_role, item.conductor_id,
             item.equipment_conductor_node_id, item.bus_conductor_node_id, item.bus_attachment_id, item.bus_id)
            for item in self.network.component_conductor_bindings
        }
        for item in injections:
            if not isinstance(item, DynamicConductorCurrentInjection):
                raise TypeError("Algebraic injection aggregation accepts typed conductor-current records only.")
            if item.component_id not in allowed_components:
                raise ValueError(f"Injection component {item.component_id!r} is not part of this prepared study.")
            if (item.project_id, item.activation_generation, item.topology_revision) != (
                self.project_id, self.activation_generation, self.source_revision[1]
            ):
                raise ValueError("Injection lifecycle provenance does not match the prepared study snapshot.")
            if item.bus_id not in self.network.bus_ids:
                raise ValueError(f"Injection references Bus {item.bus_id!r} outside the prepared network.")
            key = (item.component_id, item.equipment_id, item.terminal_role, item.conductor_id,
                   item.equipment_conductor_node_id, item.bus_conductor_node_id, item.bus_attachment_id, item.bus_id)
            if key not in captured:
                raise ValueError("Injection does not match an exact captured Core physical-conductor binding.")
            expected_base = self.bus_voltage_bases_kv.get(item.bus_id)
            if expected_base is None or not np.isclose(item.system_voltage_base_kv, expected_base, rtol=1e-9, atol=1e-12):
                raise ValueError("Injection voltage base does not match the exact prepared Bus base.")
        return build_dynamic_algebraic_injection_input(
            injections,
            simulation_time=simulation_time,
            project_id=self.project_id,
            activation_generation=self.activation_generation,
            topology_revision=self.source_revision[1],
            source_revision=self.source_revision,
            system_power_base_mva=self.base_mva,
        )

    def build_component_algebraic_injection_input(
        self,
        state: np.ndarray,
        simulation_time: float,
        bus_voltages_pu: Mapping[str, complex],
        *,
        external_inputs_provider: Callable[
            [str, np.ndarray, float, Mapping[str, complex], DynamicStageContext],
            Mapping[str, float],
        ] | None = None,
    ) -> DynamicComponentStageEvaluation:
        """Evaluate every prepared component once and retain both DAE equation outputs.

        The exact evaluation objects used to create terminal-current injections
        are returned alongside their contexts. The DAE reuses these same objects
        for differential derivative assembly after the network coupling converges.
        """
        if not self.dynamic_components:
            raise ValueError("A component algebraic injection stage requires at least one prepared dynamic component.")
        state_vector = self.dynamic_system.validate_global_state(np.asarray(state, dtype=float))
        component_states = self.dynamic_system.unpack_component_states(state_vector)
        stage_time = float(simulation_time)
        if not np.isfinite(stage_time):
            raise ValueError("Dynamic component algebraic stage time must be finite.")
        voltage_iterate = MappingProxyType({str(key): complex(value) for key, value in bus_voltages_pu.items()})
        contexts: dict[str, DynamicStageContext] = {}
        evaluations: dict[str, DynamicComponentEvaluation] = {}
        injections: list[DynamicConductorCurrentInjection] = []
        for component in self.dynamic_components:
            component_id = component.identity.component_id
            context = self.component_stage_context(
                component_id,
                state_vector,
                stage_time,
                voltage_iterate,
            )
            if external_inputs_provider is not None:
                supplied = external_inputs_provider(
                    component_id, state_vector.copy(), stage_time, voltage_iterate, context
                )
                if not isinstance(supplied, Mapping):
                    raise TypeError("Unified component-stage external input provider must return a mapping.")
                merged_inputs = dict(context.external_inputs_pu)
                for key, value in supplied.items():
                    name = str(key).strip()
                    number = float(value)
                    if not name or not np.isfinite(number):
                        raise ValueError("Unified stage external inputs require exact names and finite values.")
                    if name in merged_inputs:
                        raise ValueError(f"Unified stage external input {name!r} was supplied more than once.")
                    merged_inputs[name] = number
                context = replace(context, external_inputs_pu=merged_inputs)
            evaluation = component.evaluate(context, component_states[component_id])
            if not isinstance(evaluation, DynamicComponentEvaluation):
                raise TypeError(
                    f"Dynamic component {component_id!r} returned an invalid stage evaluation."
                )
            contexts[component_id] = context
            evaluations[component_id] = evaluation
            injections.extend(self.component_current_injections(component_id, evaluation))
        injection_input = self.build_algebraic_injection_input(
            tuple(injections),
            simulation_time=stage_time,
        )
        state_fingerprint = hashlib.sha256(
            np.asarray(state_vector, dtype=np.float64).tobytes()
        ).hexdigest()
        return DynamicComponentStageEvaluation(
            injection_input=injection_input,
            state_fingerprint=state_fingerprint,
            component_contexts=contexts,
            component_evaluations=evaluations,
        )

    def build_component_control_stage_evaluation(
        self,
        state: np.ndarray,
        simulation_time: float,
        bus_voltages_pu: Mapping[str, complex],
        *,
        external_inputs_provider: Callable[
            [str, np.ndarray, float, Mapping[str, complex], DynamicStageContext],
            Mapping[str, float],
        ] | None = None,
    ) -> DynamicControlComponentStageEvaluation:
        """Evaluate control-only components from one exact DAE state/network stage.

        No conductor-current records or DynamicAlgebraicInjectionInput are
        constructed. Optional external signals are supplied by the host from
        its accepted-step checkpoint and other authoritative study inputs.
        """
        if not self.dynamic_components:
            raise ValueError("A control-only component stage requires at least one prepared dynamic component.")
        if external_inputs_provider is not None and not callable(external_inputs_provider):
            raise TypeError("external_inputs_provider must be callable when supplied.")
        state_vector = self.dynamic_system.validate_global_state(np.asarray(state, dtype=float))
        component_states = self.dynamic_system.unpack_component_states(state_vector)
        stage_time = float(simulation_time)
        if not np.isfinite(stage_time) or stage_time < 0.0:
            raise ValueError("Control-only component stage time must be finite and non-negative.")
        voltage_iterate = MappingProxyType({
            str(key): complex(value) for key, value in bus_voltages_pu.items()
        })
        if set(voltage_iterate) != set(self.network.bus_ids) or any(
            not np.isfinite(value.real) or not np.isfinite(value.imag)
            for value in voltage_iterate.values()
        ):
            raise ValueError("Control-only stage requires the exact finite prepared-network Bus-voltage solution.")
        contexts: dict[str, DynamicStageContext] = {}
        evaluations: dict[str, DynamicComponentEvaluation] = {}
        for component in self.dynamic_components:
            component_id = component.identity.component_id
            context = self.component_stage_context(
                component_id, state_vector, stage_time, voltage_iterate
            )
            if external_inputs_provider is not None:
                supplied = external_inputs_provider(
                    component_id, state_vector.copy(), stage_time, voltage_iterate, context
                )
                if not isinstance(supplied, Mapping):
                    raise TypeError("Control-stage external input provider must return a mapping.")
                merged_inputs = dict(context.external_inputs_pu)
                for key, value in supplied.items():
                    name = str(key).strip()
                    number = float(value)
                    if not name or not np.isfinite(number):
                        raise ValueError("Control-stage external inputs require exact names and finite values.")
                    if name in merged_inputs:
                        raise ValueError(f"Control-stage external input {name!r} was supplied more than once.")
                    merged_inputs[name] = number
                context = replace(context, external_inputs_pu=merged_inputs)
            evaluation = component.evaluate(context, component_states[component_id])
            if not isinstance(evaluation, DynamicComponentEvaluation):
                raise TypeError(
                    f"Control component {component_id!r} returned an invalid DynamicComponentEvaluation."
                )
            if evaluation.terminal_outputs:
                raise ValueError(
                    f"Control-only component {component_id!r} published electrical terminal outputs; "
                    "select the electrical-injection stage path instead."
                )
            contexts[component_id] = context
            evaluations[component_id] = evaluation
        fingerprint = hashlib.sha256(
            np.asarray(state_vector, dtype=np.float64).tobytes()
        ).hexdigest()
        if self.base_mva is None or not np.isfinite(self.base_mva) or self.base_mva <= 0.0:
            raise ValueError("Control-only mechanical-power stages require the exact prepared system MVA base.")
        return DynamicControlComponentStageEvaluation(
            simulation_time=stage_time,
            project_id=self.project_id,
            activation_generation=self.activation_generation,
            topology_revision=self.source_revision[1],
            system_power_base_mva=self.base_mva,
            state_fingerprint=fingerprint,
            component_contexts=contexts,
            component_evaluations=evaluations,
        )

    @property
    def provenance(self) -> Mapping[str, object]:
        """Return the canonical, detached identity and model manifest for this run."""
        state_signals: list[Mapping[str, object]] = []
        machine_models: list[Mapping[str, object]] = []
        global_index = 0
        for machine in self.machines:
            parameters = machine.parameters
            model_type = f"{type(machine).__module__}.{type(machine).__qualname__}"
            machine_models.append(MappingProxyType({
                "machine_id": machine.machine_id,
                "bus_id": machine.bus_id,
                "declared_model_type": self.model_types.get(machine.machine_id),
                "executable_model_type": model_type,
                "parameters": MappingProxyType({
                    "H": parameters.H,
                    "Xd_prime": parameters.Xd_prime,
                    "D": parameters.D,
                    "Efd": parameters.Efd,
                }),
                "mechanical_power": self.mechanical_powers[machine.machine_id],
            }))
            # The currently prepared production path constructs the classical
            # second-order model. Do not infer labels for a future model whose
            # state semantics have not been declared by its implementation.
            if type(machine) is ClassicalSynchronousMachine and machine.state_size == 2:
                state_signals.extend((
                    MappingProxyType({
                        "signal_id": f"machine:{machine.machine_id}:rotor_angle",
                        "global_index": global_index,
                        "label": f"{machine.machine_id} — Rotor angle",
                        "state_name": "rotor_angle",
                        "unit": "rad",
                        "machine_id": machine.machine_id,
                        "quantity": "rotor_angle",
                        "component": "scalar",
                    }),
                    MappingProxyType({
                        "signal_id": f"machine:{machine.machine_id}:speed_deviation",
                        "global_index": global_index + 1,
                        "label": f"{machine.machine_id} — Speed deviation",
                        "state_name": "speed_deviation",
                        "unit": "p.u.",
                        "machine_id": machine.machine_id,
                        "quantity": "speed_deviation",
                        "component": "scalar",
                    }),
                ))
            global_index += int(machine.state_size)
        # These fingerprints have deliberately different authority and input domains:
        # canonical_topology_fingerprint comes from the canonical Core TopologySnapshot
        # captured at Power Flow preparation; prepared_network_topology_fingerprint
        # describes this detached solver-ready network, including captured equipment
        # and switching state. They are not interchangeable and are not expected to
        # be equal. Numerical parameters and PU bases remain separate compatibility
        # dimensions.
        topology_payload = {
            "schema_version": 1,
            "bus_ids": tuple(sorted(self.network.bus_ids)),
            "branches": tuple(sorted(
                (item.branch_id, item.from_bus_id, item.to_bus_id)
                for item in self.network.branches
            )),
            "transformers": tuple(sorted(
                (
                    item.branch_id, item.from_bus_id, item.to_bus_id,
                    next(
                        manifest.source_configuration_fingerprint
                        for manifest in self.network.transformer_applicability
                        if manifest.equipment_id == item.branch_id
                    ),
                )
                for item in self.network.transformers
            )),
            "shunts": tuple(sorted(
                (item.shunt_id, item.bus_id)
                for item in self.network.shunts
            )),
            "equipment_states": tuple(sorted(self.network.equipment_states.items())),
            "switch_states": tuple(sorted(self.network.breaker_states.items())),
            "switch_availability_states": tuple(sorted(self.network.switch_available_states.items())),
            "switch_connections": tuple(sorted(
                (key, tuple(value)) for key, value in self.network.switch_connections.items()
            )),
            "machine_connections": tuple(sorted(
                (key, tuple(value)) for key, value in self.network.machine_connection_paths.items()
            )),
            "machine_rotor_policies": tuple(sorted(self.network.machine_rotor_policies.items())),
            "component_conductor_bindings": tuple(sorted((item.component_id, item.equipment_id, item.terminal_role, item.conductor_id, item.conductor_role, item.equipment_conductor_node_id, item.bus_conductor_node_id, item.bus_attachment_id, item.bus_id) for item in self.network.component_conductor_bindings)),
        }
        topology_fingerprint = hashlib.sha256(
            json.dumps(topology_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        manifest = {
            "schema_version": 1,
            "model_family": ("multi_machine_with_contract_components" if self.dynamic_components else "synchronous_machine"),
            "machine_models": tuple(machine_models),
            "dynamic_system_layout": {
                "machine_count": self.dynamic_system.machine_count,
                "component_count": self.dynamic_system.component_count,
                "state_size": self.dynamic_system.state_size,
                "machine_slices": tuple({
                    "machine_id": item.machine_id,
                    "start": item.start,
                    "stop": item.stop,
                } for item in self.dynamic_system.state_layout),
                "component_slices": tuple({
                    "component_id": item.component_id,
                    "start": item.start + sum(
                        entry.size for entry in self.dynamic_system.state_layout
                    ),
                    "stop": item.stop + sum(
                        entry.size for entry in self.dynamic_system.state_layout
                    ),
                } for item in (
                    () if self.dynamic_system.component_state_layout is None
                    else self.dynamic_system.component_state_layout.slices
                )),
                "combined_initial_state": self.combined_initial_state,
            },
            "generic_dynamic_components": tuple({
                "association": self.dynamic_component_associations[index].to_dict(),
                "component_id": component.identity.component_id,
                "model_id": component.identity.model_id,
                "model_version": component.identity.model_version,
                "state_descriptors": tuple({
                    "name": item.name,
                    "unit": item.unit,
                    "base": item.base,
                    "initial_value": item.initial_value,
                    "initial_value_provenance": item.initial_value_provenance,
                } for item in component.state_descriptors),
                "initial_state": self.dynamic_component_initializations[
                    component.identity.component_id
                ].state,
                "equilibrium_residual_norm": self.dynamic_component_initializations[
                    component.identity.component_id
                ].equilibrium_residual_norm,
                "equilibrium_tolerance": self.dynamic_component_initializations[
                    component.identity.component_id
                ].equilibrium_tolerance,
                "equilibrium_verified": self.dynamic_component_initializations[
                    component.identity.component_id
                ].equilibrium_verified,
                "initialization_provenance": dict(
                    self.dynamic_component_initializations[
                        component.identity.component_id
                    ].provenance
                ),
            } for index, component in enumerate(self.dynamic_components)),
        }
        result: dict[str, object] = {
            "project_id": self.project_id,
            "activation_generation": self.activation_generation,
            "source_revision": self.source_revision,
            "topology_revision": self.network.topology_revision,
            "power_base_mva": self.base_mva,
            "bus_voltage_bases_kv": MappingProxyType(dict(self.bus_voltage_bases_kv)),
            "nominal_frequency_hz": self.nominal_frequency_hz,
            "canonical_topology_fingerprint": self.canonical_topology_fingerprint,
            "prepared_network_topology_fingerprint": MappingProxyType({
                "schema_version": 1,
                "algorithm": "sha256",
                "value": topology_fingerprint,
            }),
            "machine_connections": {
                machine_id: {
                    "switching_path": self.network.machine_connection_paths[machine_id],
                    "disconnected_rotor_policy": self.network.machine_rotor_policies[machine_id],
                }
                for machine_id in sorted(self.network.machine_connection_paths)
            },
            "initial_switch_states": dict(self.network.breaker_states),
            "switch_availability_states": dict(self.network.switch_available_states),
            "switch_connections": dict(self.network.switch_connections),
            "machine_model_manifest": MappingProxyType(manifest),
            "transformer_model_applicability": tuple(
                item.as_dict() for item in self.network.transformer_applicability
            ),
            "power_flow_operating_point": self.power_flow_operating_point,
            "event_scenario": self.event_scenario,
            "component_conductor_bindings": tuple({
                "component_id": item.component_id,
                "equipment_id": item.equipment_id,
                "equipment_type": item.equipment_type,
                "terminal_role": item.terminal_role,
                "conductor_id": item.conductor_id,
                "conductor_role": item.conductor_role,
                "equipment_conductor_node_id": item.equipment_conductor_node_id,
                "bus_conductor_node_id": item.bus_conductor_node_id,
                "bus_attachment_id": item.bus_attachment_id,
                "bus_id": item.bus_id,
                "project_id": item.project_id,
                "activation_generation": item.activation_generation,
                "topology_revision": item.topology_revision,
            } for item in self.network.component_conductor_bindings),
            "conductor_thermal_environment": None if self.thermal_environment is None else {
                "ambient_temperature_c": self.thermal_environment.ambient_temperature_c,
                "convective_heat_transfer_w_m2_c": self.thermal_environment.convective_heat_transfer_w_m2_c,
                "solar_irradiance_w_m2": self.thermal_environment.solar_irradiance_w_m2,
            },
        }
        if len(state_signals) == global_index:
            result["state_signals"] = tuple(state_signals)
        return MappingProxyType(result)

    @classmethod
    def from_power_flow(
        cls,
        prepared_power_flow: PreparedPowerFlow,
        power_flow_result: PowerFlowResult,
        dynamic_models: DynamicMachineModelRegistry,
        *,
        dynamic_component_models: DynamicComponentModelRegistry | None = None,
        model_factories: DynamicComponentModelFactoryRegistry | None = None,
        project_id: str,
        activation_generation: int,
        source_revision: tuple[int, int, int, int],
        machine_connection_paths: Mapping[str, tuple[str, ...]],
        machine_rotor_policies: Mapping[str, str],
        machine_base_mva: Mapping[str, float] | None = None,
        component_terminal_bindings: tuple[DynamicComponentTerminalBinding, ...] = (),
        component_conductor_bindings: tuple[DynamicComponentConductorBinding, ...] = (),
        switch_states: Mapping[str, bool],
        switch_available_states: Mapping[str, bool],
        switch_connections: Mapping[str, tuple[str, str]],
        event_scenario: TransientEventScenario | tuple[TransientEventScenarioItem, ...] = (),
        simulation_window: Mapping[str, float],
        thermal_environment: ConductorThermalEnvironment | None = None,
    ) -> "PreparedTransientStability":
        if not isinstance(prepared_power_flow, PreparedPowerFlow):
            raise TypeError("prepared_power_flow must be PreparedPowerFlow.")
        if not isinstance(power_flow_result, PowerFlowResult):
            raise TypeError("power_flow_result must be PowerFlowResult.")
        if not isinstance(dynamic_models, DynamicMachineModelRegistry):
            raise TypeError("dynamic_models must be DynamicMachineModelRegistry.")
        if dynamic_component_models is not None and not isinstance(dynamic_component_models, DynamicComponentModelRegistry):
            raise TypeError("dynamic_component_models must be DynamicComponentModelRegistry or None.")
        if model_factories is not None and not isinstance(model_factories, DynamicComponentModelFactoryRegistry):
            raise TypeError("model_factories must be DynamicComponentModelFactoryRegistry or None.")
        if dynamic_component_models is not None and dynamic_component_models.all() and model_factories is None:
            raise ValueError("Generic dynamic component associations require the exact model factory registry.")
        if not isinstance(source_revision, (tuple, list)) or len(source_revision) != 4 or any(
            isinstance(value, bool) or not isinstance(value, int) or value < 0
            for value in source_revision
        ):
            raise ValueError("Transient source_revision must contain four non-negative revision integers.")
        source_revision = tuple(source_revision)
        if not power_flow_result.success:
            raise ValueError("Transient stability requires a successful Power Flow operating point.")
        if not power_flow_result.bus_ids:
            raise ValueError("Transient stability requires Power Flow result bus identities.")
        if power_flow_result.bus_ids != prepared_power_flow.bus_ids:
            raise ValueError("Power Flow result bus ordering must match the prepared Power Flow snapshot.")
        if power_flow_result.snapshot_id is None or power_flow_result.snapshot_id != prepared_power_flow.input.snapshot_id:
            raise ValueError("Power Flow result must originate from the exact prepared snapshot used for transient stability.")
        if prepared_power_flow.nominal_frequency_hz is None:
            raise ValueError(
                "Transient stability requires an authoritative, consistent nominal frequency "
                "captured by Power Flow preparation."
            )
        if prepared_power_flow.canonical_topology_fingerprint is None:
            raise ValueError(
                "Transient stability requires the canonical TopologySnapshot structural fingerprint "
                "captured by Power Flow preparation."
            )
        # A transient run must be tied to the exact active project generation and topology.
        if prepared_power_flow.project_id is None or prepared_power_flow.activation_generation is None:
            raise ValueError("Transient stability requires project and activation provenance on the prepared Power Flow snapshot.")
        if project_id.strip() != prepared_power_flow.project_id.strip():
            raise ValueError("Transient project_id must match the prepared Power Flow snapshot.")
        if activation_generation != prepared_power_flow.activation_generation:
            raise ValueError("Transient activation_generation must match the prepared Power Flow snapshot.")
        if source_revision[1] != prepared_power_flow.topology_revision:
            raise ValueError("Transient source revision topology component must match the prepared Power Flow topology revision.")
        if prepared_power_flow.source_revision is None:
            raise ValueError("Transient stability requires the exact source revision captured by Power Flow preparation.")
        if tuple(prepared_power_flow.source_revision[:2]) != tuple(source_revision[:2]):
            raise ValueError("Power Flow operating-point model/topology revision does not match the transient preparation context.")
        bus_count = len(prepared_power_flow.bus_ids)
        if len(power_flow_result.voltage_magnitudes) != bus_count or len(power_flow_result.voltage_angles) != bus_count:
            raise ValueError("Power Flow result dimensions must match the prepared Power Flow snapshot.")
        if any(value <= 0.0 for value in power_flow_result.voltage_magnitudes):
            raise ValueError("Power Flow voltage magnitudes must be positive for transient initialization.")

        associations = dynamic_models.all()
        unsupported_models = tuple(
            (association.machine_id, association.model_type)
            for association in associations
            if association.model_type not in _TRANSIENT_MACHINE_MODEL_FACTORIES
        )
        if unsupported_models:
            details = ", ".join(
                f"{machine_id}={model_type!r}"
                for machine_id, model_type in unsupported_models
            )
            supported = ", ".join(sorted(_TRANSIENT_MACHINE_MODEL_FACTORIES))
            raise ValueError(
                "Transient stability cannot dispatch unsupported persisted dynamic machine models; "
                f"supported={supported!r}, received: {details}."
            )
        expected_machine_ids = {association.machine_id for association in associations}
        if set(machine_connection_paths) != expected_machine_ids:
            raise ValueError(
                "Detached machine connection paths must cover exactly the dynamic-model association identities."
            )
        if set(machine_rotor_policies) != expected_machine_ids:
            raise ValueError(
                "Disconnected rotor policies must cover exactly the dynamic-model association identities."
            )
        expected_switch_ids = {
            switch_id
            for path in machine_connection_paths.values()
            for switch_id in path
        }
        missing_switch_ids = expected_switch_ids - set(switch_states)
        if missing_switch_ids:
            raise ValueError(
                "Captured switch states are missing machine-path targets: "
                f"{sorted(missing_switch_ids)!r}."
            )
        if any(type(value) is not bool for value in switch_states.values()):
            raise TypeError("Captured detached switch states must be explicit bool values.")
        if set(switch_available_states) != set(switch_states):
            raise ValueError("Switch conduction and availability states must cover identical canonical switch identities.")
        if any(type(value) is not bool for value in switch_available_states.values()):
            raise TypeError("Captured detached switch-availability states must be explicit bool values.")
        if set(switch_connections) != set(switch_states):
            raise ValueError("Switch Bus connections, conduction states and availability states must have identical identities.")

        injection_index = {item.equipment_id: item for item in prepared_power_flow.injections}
        resolved_machine_bases: dict[str, float] = {}
        definitions: list[DynamicMachineModelDefinition] = []
        for association in associations:
            injection = injection_index.get(association.machine_id)
            if injection is None or injection.bus_id != association.bus_id:
                raise ValueError(f"Dynamic machine {association.machine_id!r} requires an exact Core injection on its associated Bus.")
            if injection.equipment_type not in {"SYNCHRONOUS_MACHINE", "SynchronousMachine"}:
                raise ValueError(f"Dynamic machine {association.machine_id!r} does not resolve to Core SynchronousMachine equipment.")
            machine_base = association.machine_base_mva if association.machine_base_mva is not None else injection.rated_power_mva
            if machine_base is None or injection.rated_power_mva is None or injection.rated_voltage_kv is None:
                raise ValueError(f"Dynamic machine {association.machine_id!r} requires captured Core rated MVA and rated kV.")
            if not np.isclose(float(machine_base), float(injection.rated_power_mva), rtol=1e-9, atol=1e-9):
                raise ValueError(f"Dynamic machine {association.machine_id!r} configured MVA base conflicts with Core nameplate.")
            if association.mechanical_power_basis != "machine_per_unit":
                raise ValueError(f"Dynamic machine {association.machine_id!r} must explicitly declare mechanical_power_basis='machine_per_unit'.")
            configured_base = (machine_base_mva or {}).get(association.machine_id)
            if configured_base is not None and not np.isclose(float(configured_base), float(machine_base), rtol=1e-9, atol=1e-9):
                raise ValueError(f"Prepared machine MVA base for {association.machine_id!r} conflicts with the Core nameplate and dynamic association.")
            resolved_machine_bases[association.machine_id] = float(machine_base)
            definitions.append(
                DynamicMachineModelDefinition(
                    machine_id=association.machine_id,
                    bus_id=association.bus_id,
                    parameters=association.parameters,
                    mechanical_power=association.mechanical_power,
                    model_type=association.model_type,
                )
            )

        machines: list[ClassicalSynchronousMachine] = []
        initial_states: list[float] = []
        mechanical: dict[str, float] = {}
        for definition in definitions:
            injection = injection_index[definition.machine_id]
            bus_index = prepared_power_flow.bus_ids.index(definition.bus_id)
            operating_point = {
                "equipment_id": injection.equipment_id, "equipment_type": injection.equipment_type,
                "bus_id": injection.bus_id, "p_mw": injection.p_mw, "q_mvar": injection.q_mvar,
                "rated_power_mva": injection.rated_power_mva, "rated_voltage_kv": injection.rated_voltage_kv,
                "system_base_mva": prepared_power_flow.base_mva,
                "terminal_voltage_base_kv": prepared_power_flow.bus_voltage_bases[definition.bus_id],
                "terminal_voltage_magnitude_pu": power_flow_result.voltage_magnitudes[bus_index],
                "terminal_voltage_angle_rad": power_flow_result.voltage_angles[bus_index],
                "power_flow_snapshot_id": power_flow_result.snapshot_id,
            }
            association = next(item for item in associations if item.machine_id == definition.machine_id)
            prepared_initial = DynamicInitialStatePreparation.prepare_equipment_operating_point(
                power_flow_result, prepared_power_flow.input, definition, operating_point,
                machine_base_mva=resolved_machine_bases[definition.machine_id],
                machine_rated_voltage_kv=float(injection.rated_voltage_kv),
                system_base_mva=float(prepared_power_flow.base_mva),
                mechanical_power_basis=str(association.mechanical_power_basis),
            )
            machine_factory = _TRANSIENT_MACHINE_MODEL_FACTORIES[definition.model_type]
            machines.append(machine_factory(definition, prepared_initial))
            initial_states.extend(prepared_initial.state_vector)
            mechanical[definition.machine_id] = definition.mechanical_power

        generic_components = ()
        generic_initializations = {}
        component_associations = (
            () if dynamic_component_models is None else dynamic_component_models.all()
        )
        if component_associations:
            if model_factories is None:
                raise ValueError("Generic dynamic components require the exact Application model factory registry.")
            component_ids = {item.component_id for item in component_associations}
            binding_index: dict[str, list[DynamicComponentTerminalBinding]] = {}
            for binding in component_terminal_bindings:
                binding_index.setdefault(binding.component_id, []).append(binding)
            if set(binding_index) != component_ids:
                raise ValueError(
                    "Dynamic component terminal bindings must cover exactly the persisted component "
                    f"identities; missing={sorted(component_ids - set(binding_index))!r}, "
                    f"orphaned={sorted(set(binding_index) - component_ids)!r}."
                )
            conductor_component_ids = {
                item.component_id for item in component_conductor_bindings
            }
            if conductor_component_ids != component_ids:
                raise ValueError(
                    "Dynamic component physical-conductor bindings must cover exactly the persisted "
                    f"component identities; missing={sorted(component_ids - conductor_component_ids)!r}, "
                    f"orphaned={sorted(conductor_component_ids - component_ids)!r}."
                )
            # Resolve and validate every exact model/version and immutable
            # configuration before invoking any component constructor. A
            # missing later factory must not leave earlier plugin objects
            # partially constructed during preparation.
            for association in component_associations:
                model_factories.validate_association(association)
            constructed = []
            for association in component_associations:
                matches = binding_index.get(association.component_id, ())
                if len(matches) != 1:
                    raise ValueError(
                        f"Dynamic component {association.component_id!r} requires exactly one captured Core terminal binding."
                    )
                binding = matches[0]
                component_conductors = tuple(
                    item for item in component_conductor_bindings
                    if item.component_id == association.component_id
                )
                if any(
                    item.equipment_id != association.equipment_id
                    or item.terminal_identity != binding.terminal_identity
                    or item.bus_id != binding.bus_id
                    or item.project_id != project_id
                    or item.activation_generation != activation_generation
                    or item.topology_revision != prepared_power_flow.topology_revision
                    for item in component_conductors
                ):
                    raise ValueError(
                        f"Dynamic component {association.component_id!r} physical-conductor bindings "
                        "do not match its exact Core equipment terminal, Bus and lifecycle binding."
                    )
                if (
                    binding.equipment_id != association.equipment_id
                    or binding.project_id != project_id
                    or binding.activation_generation != activation_generation
                    or binding.topology_revision != prepared_power_flow.topology_revision
                ):
                    raise ValueError(
                        f"Dynamic component {association.component_id!r} terminal binding provenance is inconsistent."
                    )
                try:
                    bus_index = prepared_power_flow.bus_ids.index(binding.bus_id)
                except ValueError as exc:
                    raise ValueError(
                        f"Dynamic component {association.component_id!r} Bus is absent from the exact Power Flow result."
                    ) from exc
                magnitude = float(power_flow_result.voltage_magnitudes[bus_index])
                angle_radians = float(power_flow_result.voltage_angles[bus_index])
                if not np.isfinite(magnitude) or magnitude <= 0.0 or not np.isfinite(angle_radians):
                    raise ValueError(
                        f"Dynamic component {association.component_id!r} Power Flow terminal voltage is invalid."
                    )
                terminal_key = json.dumps(
                    [binding.equipment_id, binding.terminal_role],
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                equipment_injections = tuple(
                    item for item in prepared_power_flow.injections
                    if item.equipment_id == binding.equipment_id
                )
                if len(equipment_injections) != 1:
                    raise ValueError(
                        f"Dynamic component {association.component_id!r} requires exactly one "
                        "captured equipment-level Power Flow injection record."
                    )
                equipment_injection = equipment_injections[0]
                if (
                    equipment_injection.terminal_role != binding.terminal_role
                    or equipment_injection.bus_id != binding.bus_id
                ):
                    raise ValueError(
                        f"Dynamic component {association.component_id!r} Power Flow injection "
                        "does not match its exact Core terminal and Bus binding."
                    )
                voltage_base_kv = float(prepared_power_flow.bus_voltage_bases[binding.bus_id])
                context_provenance = {
                    "component_id": association.component_id,
                    "project_id": project_id,
                    "activation_generation": str(activation_generation),
                    "topology_revision": str(prepared_power_flow.topology_revision),
                    "power_flow_snapshot_id": str(power_flow_result.snapshot_id),
                    "source_revision": json.dumps(tuple(source_revision), separators=(",", ":")),
                    "equipment_id": binding.equipment_id,
                    "terminal_role": binding.terminal_role,
                    "bus_id": binding.bus_id,
                    "bus_voltage_base_kv": repr(voltage_base_kv),
                    "system_power_base_mva": repr(float(prepared_power_flow.base_mva)),
                    "equipment_power_p_mw": repr(float(equipment_injection.p_mw)),
                    "equipment_power_q_mvar": repr(float(equipment_injection.q_mvar)),
                    "equipment_power_convention": "signed_Core_injection_mw_mvar",
                    "voltage_convention": "positive_sequence_bus_per_unit; angle_radians",
                }
                if equipment_injection.rated_power_mva is not None:
                    context_provenance["equipment_rated_power_mva"] = repr(
                        float(equipment_injection.rated_power_mva)
                    )
                if equipment_injection.rated_voltage_kv is not None:
                    context_provenance["equipment_rated_voltage_kv"] = repr(
                        float(equipment_injection.rated_voltage_kv)
                    )
                configuration = association.configuration
                if configuration.get("bus_id") != binding.bus_id:
                    raise ValueError(
                        f"Dynamic component {association.component_id!r} configured Bus does not "
                        "match its captured Core terminal binding."
                    )
                if association.model_id == "PSS_E_GGOV1":
                    if configuration.get("machine_id") != binding.equipment_id:
                        raise ValueError("GGOV1 machine_id must equal the exact Core equipment identity owning its terminal.")
                    if configuration.get("terminal_role") != binding.terminal_role:
                        raise ValueError("GGOV1 terminal_role must equal the exact canonical Core terminal role.")
                    turbine_rating_mw = configuration.get("turbine_rating_mw")
                    if isinstance(turbine_rating_mw, bool) or not isinstance(turbine_rating_mw, (int, float)) or not np.isfinite(turbine_rating_mw) or float(turbine_rating_mw) <= 0.0:
                        raise ValueError("GGOV1 requires an explicit positive finite turbine_rating_mw.")
                    context_provenance["terminal_id"] = terminal_key
                    context_provenance["turbine_rating_mw"] = repr(float(turbine_rating_mw))
                power_base_mva = configuration.get("power_base_mva")
                if isinstance(power_base_mva, bool) or not isinstance(power_base_mva, (int, float)) or not np.isfinite(power_base_mva) or float(power_base_mva) <= 0.0:
                    raise ValueError(
                        f"Dynamic component {association.component_id!r} requires an explicit positive power_base_mva."
                    )
                if equipment_injection.rated_power_mva is None or not np.isclose(
                    float(power_base_mva), float(equipment_injection.rated_power_mva), rtol=1e-9, atol=1e-9
                ):
                    raise ValueError(
                        f"Dynamic component {association.component_id!r} power base must match its captured Core nameplate MVA."
                    )
                phase_sequence = configuration.get("phase_sequence")
                if phase_sequence not in {"ABC", "ACB"}:
                    raise ValueError(
                        f"Dynamic component {association.component_id!r} requires explicit ABC/ACB phase sequence."
                    )
                context_provenance["phase_sequence"] = phase_sequence
                external_inputs = {
                    "mechanical_power": float(configuration["mechanical_power_pu"]),
                    "electrical_power_p": float(equipment_injection.p_mw) / float(power_base_mva),
                    "electrical_power_q": float(equipment_injection.q_mvar) / float(power_base_mva),
                } if "mechanical_power_pu" in configuration else {}
                if association.model_id == "PSS_E_GGOV1":
                    turbine_rating_mw = float(configuration["turbine_rating_mw"])
                    machine_id = str(configuration["machine_id"])
                    if machine_id != binding.equipment_id:
                        raise ValueError("GGOV1 machine_id must equal its exact Core equipment identity.")
                    machine_index = next(
                        (index for index, machine in enumerate(machines) if machine.machine_id == machine_id),
                        None,
                    )
                    if machine_index is None:
                        raise ValueError(f"GGOV1 machine {machine_id!r} has no matching prepared synchronous-machine model.")
                    machine = machines[machine_index]
                    if not isinstance(machine, ClassicalSynchronousMachine):
                        raise ValueError("GGOV1 currently requires the canonical classical synchronous-machine state contract.")
                    state_start = sum(item.state_size for item in machines[:machine_index])
                    machine_state = np.asarray(
                        initial_states[state_start:state_start + machine.state_size], dtype=float
                    )
                    if machine_state.size != 2:
                        raise ValueError("GGOV1 requires the exact classical [delta, omega] machine state.")
                    external_inputs.update({
                        "electrical_power_pu": float(equipment_injection.p_mw) / turbine_rating_mw,
                        "speed_deviation_pu": float(machine_state[1]),
                    })
                    initial_inputs = configuration.get("initial_inputs")
                    if not isinstance(initial_inputs, Mapping):
                        raise ValueError("GGOV1 requires an explicit initial_inputs mapping for its Power Flow equilibrium evaluation.")
                    for input_name, input_value in initial_inputs.items():
                        if isinstance(input_value, bool) or not isinstance(input_value, (int, float)) or not np.isfinite(input_value):
                            raise ValueError(f"GGOV1 initial input {input_name!r} must be finite numeric data.")
                        if input_name in external_inputs:
                            raise ValueError(f"GGOV1 initial input {input_name!r} duplicates a derived Power Flow input.")
                        external_inputs[str(input_name)] = float(input_value)
                context = DynamicStageContext(
                    simulation_time=0.0,
                    terminal_voltages_pu={
                        terminal_key: cmath.rect(magnitude, angle_radians)
                    },
                    external_inputs_pu=external_inputs,
                    topology_revision=prepared_power_flow.topology_revision,
                    provenance=context_provenance,
                )
                component, initialization = model_factories.create_and_initialize(
                    association,
                    context,
                )
                constructed.append(component)
                generic_initializations[association.component_id] = initialization
            generic_components = tuple(constructed)

        transformer_applicability = tuple(
            item.applicability_manifest.bind_source_revision(tuple(prepared_power_flow.source_revision))
            for item in prepared_power_flow.transformers
            if item.applicability_manifest is not None
        )
        if len(transformer_applicability) != len(prepared_power_flow.transformers):
            missing = tuple(
                item.branch_id for item in prepared_power_flow.transformers
                if item.applicability_manifest is None
            )
            raise ValueError(
                "Transient preparation requires Transformer applicability evidence "
                f"captured during Power Flow preparation; missing={missing!r}."
            )
        bound_manifests_by_id = {
            item.equipment_id: item for item in transformer_applicability
        }
        transient_transformers = tuple(
            replace(
                item,
                applicability_manifest=bound_manifests_by_id[item.branch_id],
            )
            for item in prepared_power_flow.transformers
        )
        network = DetachedTransientNetworkState(
            bus_ids=prepared_power_flow.bus_ids,
            branches=prepared_power_flow.branches,
            transformers=transient_transformers,
            transformer_applicability=transformer_applicability,
            shunts=prepared_power_flow.shunts,
            breaker_states=switch_states,
            switch_available_states=switch_available_states,
            switch_connections=switch_connections,
            machine_connection_paths=machine_connection_paths,
            machine_rotor_policies=machine_rotor_policies,
            machine_base_mva=resolved_machine_bases,
            nominal_frequency_hz=float(prepared_power_flow.nominal_frequency_hz),
            project_id=project_id,
            activation_generation=activation_generation,
            source_revision=source_revision,
            equipment_states={

                element.branch_id: bool(element.in_service)
                for element in (*prepared_power_flow.branches, *prepared_power_flow.transformers)
            } | {
                element.shunt_id: bool(element.in_service)
                for element in prepared_power_flow.shunts
            },
            topology_revision=prepared_power_flow.topology_revision,
            component_terminal_bindings=component_terminal_bindings,
            component_conductor_bindings=component_conductor_bindings,
        )
        return cls(
            network,
            project_id,
            activation_generation,
            source_revision,
            tuple(machines),
            mechanical,
            tuple(initial_states),
            {definition.machine_id: definition.model_type for definition in definitions},
            prepared_power_flow.base_mva,
            prepared_power_flow.bus_voltage_bases,
            prepared_power_flow.nominal_frequency_hz,
            prepared_power_flow.canonical_topology_fingerprint,
            cls._operating_point_manifest(prepared_power_flow, power_flow_result, project_id, activation_generation, tuple(prepared_power_flow.source_revision)),
            cls._event_scenario_manifest(event_scenario, simulation_window),
            thermal_environment,
            generic_components,
            generic_initializations,
            tuple(component_associations),
        )

    @staticmethod
    def _operating_point_manifest(
        prepared: PreparedPowerFlow,
        result: PowerFlowResult,
        project_id: str,
        activation_generation: int,
        source_revision: tuple[int, int, int, int],
    ) -> Mapping[str, object]:
        """Capture exact PF input, solved voltages and prepared network evidence."""
        matrix = prepared.ybus.matrix.tocsr(copy=True)
        matrix.sum_duplicates()
        matrix.sort_indices()
        matrix.eliminate_zeros()
        digest = hashlib.sha256()
        digest.update(str(matrix.shape).encode("ascii"))
        for values in (matrix.indptr, matrix.indices, matrix.data):
            digest.update(np.asarray(values).tobytes())
        input_data = prepared.input.as_dict()
        input_data["bus_types"] = tuple(value.value for value in prepared.input.bus_types)
        network_model = {
            "branches": tuple({
                "id": item.branch_id, "from_bus_id": item.from_bus_id,
                "to_bus_id": item.to_bus_id, "r_pu": item.r_pu,
                "x_pu": item.x_pu, "b_pu": item.b_pu, "in_service": item.in_service,
            } for item in prepared.branches),
            "transformers": tuple({
                "id": item.branch_id, "from_bus_id": item.from_bus_id,
                "to_bus_id": item.to_bus_id, "r_pu": item.r_pu,
                "x_pu": item.x_pu, "b_pu": item.b_pu, "tap": item.tap,
                "shift": item.shift, "in_service": item.in_service,
                "applicability_manifest": (
                    None if item.applicability_manifest is None
                    else item.applicability_manifest.bind_source_revision(tuple(source_revision)).as_dict()
                ),
            } for item in prepared.transformers),
            "shunts": tuple({
                "id": item.shunt_id, "bus_id": item.bus_id,
                "g_pu": item.g_pu, "b_pu": item.b_pu, "in_service": item.in_service,
            } for item in prepared.shunts),
            "injections": tuple({
                "equipment_id": item.equipment_id,
                "equipment_type": item.equipment_type,
                "terminal_role": item.terminal_role,
                "bus_id": item.bus_id,
                "p_mw": item.p_mw,
                "q_mvar": item.q_mvar,
                "rated_power_mva": item.rated_power_mva,
                "rated_voltage_kv": item.rated_voltage_kv,
            } for item in prepared.injections),
        }
        return PowerFlowOperatingPointSnapshot(
            snapshot_id=prepared.input.snapshot_id,
            project_id=project_id,
            activation_generation=activation_generation,
            source_revision=tuple(source_revision),
            topology_revision=int(prepared.topology_revision),
            bus_ids=prepared.bus_ids,
            input_data=input_data,
            solved_voltage_magnitudes=result.voltage_magnitudes,
            solved_voltage_angles=result.voltage_angles,
            solver_iterations=result.iterations,
            solver_error=result.error,
            solver_history=result.history,
            pv_to_pq_transitions=result.pv_to_pq,
            solver_message=result.message,
            base_mva=prepared.base_mva,
            bus_voltage_bases_kv=prepared.bus_voltage_bases,
            nominal_frequency_hz=float(prepared.nominal_frequency_hz),
            canonical_topology_fingerprint=str(prepared.canonical_topology_fingerprint),
            network_model=network_model,
            ybus_fingerprint=digest.hexdigest(),
        ).as_dict()

    @staticmethod
    def _event_scenario_manifest(
        scenario: TransientEventScenario | tuple[TransientEventScenarioItem, ...],
        simulation_window: Mapping[str, float],
    ) -> Mapping[str, object]:
        if isinstance(scenario, TransientEventScenario):
            event_data = scenario.as_dict()
        else:
            if isinstance(scenario, (str, bytes)):
                raise TypeError("event_scenario must be a TransientEventScenario or sequence of scenario items.")
            event_data = TransientEventScenario(tuple(scenario)).as_dict()
        if not isinstance(simulation_window, Mapping) or set(simulation_window) != {"start_time", "end_time", "dt"}:
            raise ValueError("Transient simulation_window must declare start_time, end_time and dt.")
        start = float(simulation_window["start_time"])
        end = float(simulation_window["end_time"])
        step = float(simulation_window["dt"])
        if not all(np.isfinite(value) for value in (start, end, step)) or start < 0.0 or end <= start or step <= 0.0:
            raise ValueError("Transient simulation window must be finite, ordered and use a positive step.")
        return MappingProxyType({
            "schema_version": 1,
            "start_time": start,
            "end_time": end,
            "dt": step,
            "events": event_data["events"],
        })


class _PreparedTransientPassiveView:
    def __init__(self, state: DetachedTransientNetworkState) -> None:
        self.bus_ids = state.bus_ids
        self.branches = tuple(branch for branch in state.branches if state.is_element_conducting(branch.branch_id, branch.in_service))
        self.transformers = tuple(transformer for transformer in state.transformers if state.is_element_conducting(transformer.branch_id, transformer.in_service))
        self.shunts = tuple(shunt for shunt in state.shunts if state.is_element_conducting(shunt.shunt_id, shunt.in_service))
        self.topology_revision = state.topology_revision


class TransientNetworkSolver:
    """Solve detached passive network with machine Norton and typed component-current sources."""

    def __init__(
        self,
        network_state: DetachedTransientNetworkState,
        machine_system: MultiMachineSystem,
        *,
        system_base_mva: float | None = None,
        bus_voltage_bases_kv: Mapping[str, float] | None = None,
        residual_tolerance: float = 1e-10,
        condition_limit: float = 1e12,
    ) -> None:
        if not isinstance(network_state, DetachedTransientNetworkState):
            raise TypeError("network_state must be DetachedTransientNetworkState.")
        if not isinstance(machine_system, MultiMachineSystem):
            raise TypeError("machine_system must be MultiMachineSystem.")
        machine_ids = tuple(machine.machine_id for machine in machine_system.machines)
        if len(machine_ids) != len(set(machine_ids)):
            raise ValueError("Transient network solver received duplicate dynamic machine identities.")
        if set(machine_ids) != set(network_state.machine_connection_paths):
            missing = sorted(set(machine_ids) - set(network_state.machine_connection_paths))
            unexpected = sorted(set(network_state.machine_connection_paths) - set(machine_ids))
            raise ValueError(
                "Transient Norton-source gating requires exactly one validated detached connection path "
                f"per machine; missing={missing!r}, unexpected={unexpected!r}."
            )
        if not np.isfinite(residual_tolerance) or residual_tolerance <= 0.0:
            raise ValueError("residual_tolerance must be finite and positive.")
        if not np.isfinite(condition_limit) or condition_limit <= 1.0:
            raise ValueError("condition_limit must be finite and greater than one.")
        self.network_state = network_state
        self.machine_system = machine_system
        self.system_base_mva = None if system_base_mva is None else float(system_base_mva)
        if self.system_base_mva is not None and (not np.isfinite(self.system_base_mva) or self.system_base_mva <= 0.0):
            raise ValueError("Transient network system_base_mva must be positive and finite.")
        self.bus_voltage_bases_kv = {str(key): float(value) for key, value in (bus_voltage_bases_kv or {}).items()}
        if any(not np.isfinite(value) or value <= 0.0 for value in self.bus_voltage_bases_kv.values()):
            raise ValueError("Transient network Bus voltage bases must be positive and finite.")
        self.residual_tolerance = float(residual_tolerance)
        self.condition_limit = float(condition_limit)

    def solve(
        self,
        state: np.ndarray,
        time: float,
        component_injection_input: DynamicAlgebraicInjectionInput | None = None,
    ) -> AlgebraicNetworkSolution:
        evaluation_time = float(time)
        if not np.isfinite(evaluation_time):
            raise ValueError("Transient algebraic evaluation time must be finite.")
        dynamic_state = self.machine_system.validate_global_state(np.asarray(state, dtype=float))
        if self.machine_system.component_count and component_injection_input is None:
            raise ValueError("Registered dynamic components require an explicit same-stage algebraic current-injection input; omission is not treated as zero current.")
        if component_injection_input is not None:
            self._validate_component_injection_input(component_injection_input, evaluation_time)
        passive = YBusBuilder().build(_PreparedTransientPassiveView(self.network_state))
        matrix = passive.matrix.toarray().astype(np.complex128, copy=True)
        matrix, bus_to_index, reduced_bus_ids = self._contract_closed_switches(
            matrix,
            passive.bus_ids,
        )
        source = np.zeros(len(reduced_bus_ids), dtype=np.complex128)

        self._apply_active_fault(matrix, self.network_state.active_fault, bus_to_index)

        source_ids: list[str] = []
        offset = 0
        for machine in self.machine_system.machines:
            local_state = dynamic_state[offset:offset + machine.state_size]
            offset += machine.state_size
            bus_id = str(machine.bus_id)
            if bus_id not in bus_to_index:
                raise ValueError(f"Machine '{machine.machine_id}' references unknown bus '{bus_id}'.")
            # Rotor state is always retained in the global differential state.
            # The electrical Norton equivalent is included only while every
            # explicitly captured breaker-controlled path component conducts.
            if not self.network_state.is_machine_connected(machine.machine_id):
                continue
            index = bus_to_index[bus_id]
            delta = float(local_state[0])
            e_internal = float(machine.parameters.Efd) * np.exp(1j * delta)
            admittance = 1.0 / (1j * float(machine.parameters.Xd_prime))
            matrix[index, index] += admittance
            source[index] += admittance * e_internal
            source_ids.append(str(machine.machine_id))

        if component_injection_input is not None:
            for node in component_injection_input.nodes:
                if node.bus_id not in bus_to_index:
                    raise ValueError(f"Component injection references Bus {node.bus_id!r} outside the contracted algebraic network.")
                # Positive-into-network per-unit current is the RHS source in Y V = I.
                source[bus_to_index[node.bus_id]] += node.current_system_pu
                source_ids.extend(f"component:{item.component_id}:{item.terminal_role}" for item in node.contributions)

        # Partition after detached switch contraction. Each supported-source
        # island is solved independently so a singular block cannot hide the
        # result and diagnostics of another island.
        island_partition = self._partition_islands(
            self.network_state, self.machine_system, bus_to_index, reduced_bus_ids,
            component_injection_input=component_injection_input,
        )
        if not np.all(np.isfinite(matrix.real)) or not np.all(np.isfinite(matrix.imag)):
            raise ValueError(
                f"Transient algebraic matrix contains non-finite coefficients; "
                f"buses={tuple(reduced_bus_ids)}, topology_revision={self.network_state.topology_revision}."
            )
        if not np.all(np.isfinite(source.real)) or not np.all(np.isfinite(source.imag)):
            raise ValueError(
                f"Transient algebraic source vector contains non-finite values; "
                f"buses={tuple(reduced_bus_ids)}, topology_revision={self.network_state.topology_revision}."
            )

        (
            voltages,
            island_solve_records,
            overall_status,
            aggregate_condition,
            aggregate_absolute_residual,
            aggregate_normalized_residual,
            diagnostics,
        ) = self._solve_island_blocks(
            matrix,
            source,
            island_partition,
            residual_tolerance=self.residual_tolerance,
            condition_limit=self.condition_limit,
        )

        context = {
            "topology_revision": self.network_state.topology_revision,
            "simulation_time": evaluation_time,
            "bus_ids": tuple(reduced_bus_ids),
            "source_ids": tuple(source_ids),
            "active_fault_id": getattr(self.network_state.active_fault, "fault_id", None),
            "active_fault_bus_id": getattr(self.network_state.active_fault, "bus_id", None),
            "active_fault_type": (
                str(getattr(getattr(self.network_state.active_fault, "fault_type", None), "value",
                            getattr(self.network_state.active_fault, "fault_type", None)))
                if self.network_state.active_fault is not None else None
            ),
            "study_provenance": {
                "project_id": self.network_state.project_id,
                "activation_generation": self.network_state.activation_generation,
                "source_revision": self.network_state.source_revision,
                "machine_connection_states": {
                    machine.machine_id: bool(self.network_state.is_machine_connected(machine.machine_id))
                    for machine in self.machine_system.machines
                },
                "machine_connection_paths": {
                    machine_id: tuple(path)
                    for machine_id, path in self.network_state.machine_connection_paths.items()
                },
                "machine_base_mva": dict(self.network_state.machine_base_mva),
                "nominal_frequency_hz": self.network_state.nominal_frequency_hz,
                "machine_inertia_constants": {
                    machine.machine_id: float(machine.parameters.H)
                    for machine in self.machine_system.machines
                },
                "component_current_injection_input": None if component_injection_input is None else {
                    "fingerprint": component_injection_input.fingerprint,
                    "simulation_time": component_injection_input.simulation_time,
                    "source_revision": component_injection_input.source_revision,
                    "topology_revision": component_injection_input.topology_revision,
                    "system_base_mva": component_injection_input.system_power_base_mva,
                    "bus_ids": tuple(node.bus_id for node in component_injection_input.nodes),
                    "contributions": tuple({
                        "bus_id": node.bus_id, "component_id": item.component_id,
                        "equipment_id": item.equipment_id, "terminal_role": item.terminal_role,
                        "conductor_ids": item.conductor_ids,
                        "phase_sequence": item.phase_sequence,
                        "equipment_conductor_node_ids": item.equipment_conductor_node_ids,
                        "bus_conductor_node_ids": item.bus_conductor_node_ids,
                        "bus_attachment_ids": item.bus_attachment_ids,
                        "sign_convention": item.sign_convention,
                        "system_power_base_mva": item.system_power_base_mva,
                        "system_voltage_base_kv": item.system_voltage_base_kv,
                        "current_system_pu": (item.current_system_pu.real, item.current_system_pu.imag),
                    } for node in component_injection_input.nodes for item in node.contributions),
                },
                "island_partition": {
                    "schema_version": 1,
                    "topology_revision": self.network_state.topology_revision,
                    "supported_source_types": (
                        "classical_synchronous_machine_norton",
                        *(("dynamic_component_terminal_current_injection",) if component_injection_input is not None else ()),
                    ),
                    "aggregate_condition_policy": "maximum_of_island_condition_numbers",
                    "aggregate_residual_policy": "maximum_of_island_normalized_backward_errors",
                    "islands": tuple(island_solve_records),
                },
            },
            "switch_states": dict(self.network_state.breaker_states),
            "switch_availability_states": dict(self.network_state.switch_available_states),
            "equipment_states": dict(self.network_state.equipment_states),
        }
        solved_bus_voltages = {
            bus_id: complex(voltages[bus_to_index[bus_id]])
            for bus_id in passive.bus_ids
        }
        component_injection_result = None
        if component_injection_input is not None:
            component_injection_result = DynamicAlgebraicInjectionResult(
                input_fingerprint=component_injection_input.fingerprint,
                simulation_time=evaluation_time,
                topology_revision=component_injection_input.topology_revision,
                source_revision=component_injection_input.source_revision,
                accepted=overall_status == "ACCEPTED",
                status=overall_status,
                bus_voltages=solved_bus_voltages,
                normalized_residual=aggregate_normalized_residual,
                residual_tolerance=self.residual_tolerance,
                condition_number=aggregate_condition,
                condition_limit=self.condition_limit,
                diagnostics=tuple(diagnostics),
            )
        return AlgebraicNetworkSolution(
            bus_voltages=solved_bus_voltages,
            status=overall_status,
            accepted=overall_status == "ACCEPTED",
            quality_verified=True,
            solver_name="numpy.linalg.solve",
            absolute_residual_norm=aggregate_absolute_residual,
            normalized_residual=aggregate_normalized_residual,
            residual_tolerance=self.residual_tolerance,
            condition_number=aggregate_condition,
            condition_limit=self.condition_limit,
            diagnostics=tuple(diagnostics),
            branch_currents=self._calculate_branch_currents(solved_bus_voltages),
            component_injection_result=component_injection_result,
            **context,
        )

    def _validate_component_injection_input(
        self,
        injection_input: DynamicAlgebraicInjectionInput,
        evaluation_time: float,
    ) -> None:
        if not isinstance(injection_input, DynamicAlgebraicInjectionInput):
            raise TypeError("component_injection_input must be DynamicAlgebraicInjectionInput.")
        state = self.network_state
        if state.project_id is None or state.activation_generation is None or state.source_revision is None:
            raise ValueError("Component current injection requires complete detached project/activation/source provenance.")
        if (injection_input.project_id != state.project_id
            or injection_input.activation_generation != state.activation_generation
            or injection_input.source_revision != state.source_revision
            or injection_input.topology_revision != state.source_revision[1]):
            raise ValueError("Component current injection project, activation or source-topology provenance is stale.")
        if not np.isclose(injection_input.simulation_time, evaluation_time, rtol=0.0, atol=1e-12):
            raise ValueError("Component current injection time does not match the algebraic DAE stage.")
        if self.system_base_mva is None or not np.isclose(
            injection_input.system_power_base_mva, self.system_base_mva, rtol=1e-9, atol=1e-12
        ):
            raise ValueError("Component current injection requires an exact matching prepared system MVA base.")
        if not self.bus_voltage_bases_kv:
            raise ValueError("Component current injection requires the prepared Bus voltage-base map.")
        dynamic_component_ids = {item.identity.component_id for item in self.machine_system.components}
        binding_keys = {
            (item.component_id, item.equipment_id, item.terminal_role, item.conductor_id,
             item.equipment_conductor_node_id, item.bus_conductor_node_id, item.bus_attachment_id, item.bus_id)
            for item in state.component_conductor_bindings
        }
        for node in injection_input.nodes:
            if node.bus_id not in state.bus_ids:
                raise ValueError(f"Component injection references unknown canonical Bus {node.bus_id!r}.")
            expected_voltage_base = self.bus_voltage_bases_kv.get(node.bus_id)
            if expected_voltage_base is None or not np.isclose(
                node.system_voltage_base_kv, expected_voltage_base, rtol=1e-9, atol=1e-12
            ):
                raise ValueError(f"Component injection voltage base does not match canonical Bus {node.bus_id!r}.")
            for contribution in node.contributions:
                if contribution.component_id not in dynamic_component_ids:
                    raise ValueError(f"Component injection references unregistered dynamic component {contribution.component_id!r}.")
                if contribution.sign_convention != "positive_into_network":
                    raise ValueError("Component injection current direction must be positive_into_network.")
                physical_keys = {
                    (contribution.component_id, contribution.equipment_id, contribution.terminal_role,
                     conductor_id, equipment_node_id, bus_node_id, attachment_id, node.bus_id)
                    for conductor_id, equipment_node_id, bus_node_id, attachment_id in zip(
                        contribution.conductor_ids, contribution.equipment_conductor_node_ids,
                        contribution.bus_conductor_node_ids, contribution.bus_attachment_ids
                    )
                }
                if not physical_keys.issubset(binding_keys):
                    raise ValueError("Component injection phase identities do not match the captured Core conductor bindings.")

    @staticmethod
    def _solve_island_blocks(
        matrix: np.ndarray,
        source: np.ndarray,
        island_partition: tuple[dict[str, object], ...],
        *,
        residual_tolerance: float,
        condition_limit: float,
    ) -> tuple[
        np.ndarray,
        tuple[dict[str, object], ...],
        str,
        float,
        float,
        float,
        tuple[str, ...],
    ]:
        """Solve each supported-source island independently and retain local quality."""
        voltages = np.zeros(len(source), dtype=np.complex128)
        solve_records: list[dict[str, object]] = []
        aggregate_condition = 1.0
        aggregate_absolute_residual = 0.0
        aggregate_normalized_residual = 0.0
        overall_status = "ACCEPTED"
        diagnostics: list[str] = []
        status_priority = {
            "ACCEPTED": 0,
            "RESIDUAL_REJECTED": 1,
            "ILL_CONDITIONED": 2,
            "NON_FINITE": 3,
            "SINGULAR": 4,
        }

        for island in island_partition:
            indices = np.asarray(island["indices"], dtype=int)
            record = {key: value for key, value in island.items() if key != "indices"}
            if not island["supported_dynamic_source_present"]:
                record.update({
                    "solve_status": "ZERO_VOLTAGE_POLICY_APPLIED",
                    "accepted": True,
                    "condition_number": None,
                    "absolute_residual_norm": None,
                    "normalized_residual": None,
                    "diagnostics": (),
                })
                solve_records.append(record)
                continue

            local_matrix = matrix[np.ix_(indices, indices)]
            local_source = source[indices]
            island_status = "ACCEPTED"
            island_diagnostics: list[str] = []
            local_condition: float | None = None
            local_absolute_residual: float | None = None
            local_normalized_residual: float | None = None
            local_voltages: np.ndarray | None = None

            try:
                local_condition = float(np.linalg.cond(local_matrix, p=np.inf))
            except np.linalg.LinAlgError as exc:
                island_status = "SINGULAR"
                local_condition = float("inf")
                island_diagnostics.append(f"Condition estimation failed: {exc}")

            if island_status == "ACCEPTED" and (
                local_condition is None or not np.isfinite(local_condition)
            ):
                island_status = "SINGULAR"
                local_condition = float("inf")
                island_diagnostics.append(
                    "The island algebraic matrix is singular (infinite condition estimate)."
                )

            if island_status == "ACCEPTED":
                try:
                    local_voltages = np.linalg.solve(local_matrix, local_source)
                except np.linalg.LinAlgError as exc:
                    island_status = "SINGULAR"
                    local_condition = float("inf")
                    island_diagnostics.append(f"Direct island solve failed: {exc}")

            if island_status == "ACCEPTED" and local_voltages is not None:
                if not np.all(np.isfinite(local_voltages.real)) or not np.all(np.isfinite(local_voltages.imag)):
                    island_status = "NON_FINITE"
                    island_diagnostics.append("Island solve returned non-finite bus voltages.")
                else:
                    local_residual = local_matrix @ local_voltages - local_source
                    local_absolute_residual = float(np.linalg.norm(local_residual, ord=np.inf))
                    matrix_norm = float(np.linalg.norm(local_matrix, ord=np.inf))
                    voltage_norm = float(np.linalg.norm(local_voltages, ord=np.inf))
                    source_norm = float(np.linalg.norm(local_source, ord=np.inf))
                    scale = matrix_norm * voltage_norm + source_norm
                    local_normalized_residual = (
                        local_absolute_residual / scale if scale > 0.0
                        else (0.0 if local_absolute_residual == 0.0 else float("inf"))
                    )
                    if not np.isfinite(local_absolute_residual) or not np.isfinite(local_normalized_residual):
                        island_status = "NON_FINITE"
                        local_absolute_residual = None
                        local_normalized_residual = None
                        island_diagnostics.append("Island residual evaluation produced non-finite values.")
                    else:
                        if local_condition is not None and local_condition > condition_limit:
                            island_status = "ILL_CONDITIONED"
                            island_diagnostics.append(
                                f"Island condition estimate {local_condition:.6g} exceeds limit {condition_limit:.6g}."
                            )
                        if local_normalized_residual > residual_tolerance:
                            if island_status == "ACCEPTED":
                                island_status = "RESIDUAL_REJECTED"
                            island_diagnostics.append(
                                f"Island normalized backward error {local_normalized_residual:.6g} exceeds tolerance {residual_tolerance:.6g}."
                            )
                        voltages[indices] = local_voltages

            if local_condition is not None:
                if np.isinf(local_condition):
                    aggregate_condition = float("inf")
                elif np.isfinite(aggregate_condition):
                    aggregate_condition = max(aggregate_condition, local_condition)
            if local_absolute_residual is not None:
                aggregate_absolute_residual = max(aggregate_absolute_residual, local_absolute_residual)
            if local_normalized_residual is not None and np.isfinite(local_normalized_residual):
                aggregate_normalized_residual = max(aggregate_normalized_residual, local_normalized_residual)
            if status_priority[island_status] > status_priority[overall_status]:
                overall_status = island_status

            for message in island_diagnostics:
                diagnostics.append(f"{island['island_id']} buses={island['bus_ids']}: {message}")
            record.update({
                "solve_status": island_status,
                "accepted": island_status == "ACCEPTED",
                "condition_number": local_condition,
                "absolute_residual_norm": local_absolute_residual,
                "normalized_residual": local_normalized_residual,
                "diagnostics": tuple(island_diagnostics),
            })
            solve_records.append(record)

        return (
            voltages,
            tuple(solve_records),
            overall_status,
            aggregate_condition,
            aggregate_absolute_residual,
            aggregate_normalized_residual,
            tuple(diagnostics),
        )

    @staticmethod
    def _partition_islands(
        network_state: DetachedTransientNetworkState,
        machine_system: MultiMachineSystem,
        bus_to_index: Mapping[str, int],
        reduced_bus_ids: tuple[str, ...],
        *,
        component_injection_input: DynamicAlgebraicInjectionInput | None = None,
    ) -> tuple[dict[str, object], ...]:
        """Build deterministic components from the effective detached conductive network."""
        parent = {index: index for index in range(len(reduced_bus_ids))}

        def find(index: int) -> int:
            while parent[index] != index:
                parent[index] = parent[parent[index]]
                index = parent[index]
            return index

        def union(first: int, second: int) -> None:
            a, b = find(first), find(second)
            if a != b:
                low, high = sorted((a, b))
                parent[high] = low

        active_branches = []
        for branch in network_state.branches:
            if not branch.in_service or not network_state.is_element_conducting(branch.branch_id, branch.in_service):
                continue
            union(bus_to_index[branch.from_bus_id], bus_to_index[branch.to_bus_id])
            active_branches.append(branch)

        active_transformers = []
        for transformer in network_state.transformers:
            if not transformer.in_service or not network_state.is_element_conducting(transformer.branch_id, transformer.in_service):
                continue
            union(bus_to_index[transformer.from_bus_id], bus_to_index[transformer.to_bus_id])
            active_transformers.append(transformer)

        for switch_id, (from_bus, to_bus) in network_state.switch_connections.items():
            if network_state.breaker_states[switch_id] and network_state.switch_available_states[switch_id]:
                union(bus_to_index[from_bus], bus_to_index[to_bus])

        buses_by_root: dict[int, list[str]] = {}
        for bus_id, index in bus_to_index.items():
            buses_by_root.setdefault(find(index), []).append(str(bus_id))

        branches_by_root: dict[int, list[str]] = {root: [] for root in buses_by_root}
        transformers_by_root: dict[int, list[str]] = {root: [] for root in buses_by_root}
        shunts_by_root: dict[int, list[str]] = {root: [] for root in buses_by_root}
        for branch in active_branches:
            branches_by_root[find(bus_to_index[branch.from_bus_id])].append(str(branch.branch_id))
        for transformer in active_transformers:
            transformers_by_root[find(bus_to_index[transformer.from_bus_id])].append(str(transformer.branch_id))
        for shunt in network_state.shunts:
            if shunt.in_service and network_state.is_element_conducting(shunt.shunt_id, shunt.in_service):
                shunts_by_root[find(bus_to_index[shunt.bus_id])].append(str(shunt.shunt_id))

        sources_by_root: dict[int, list[str]] = {root: [] for root in buses_by_root}
        for machine in machine_system.machines:
            if not network_state.is_machine_connected(machine.machine_id):
                continue
            bus_id = str(machine.bus_id)
            if bus_id not in bus_to_index:
                raise ValueError(
                    f"Dynamic machine '{machine.machine_id}' references unknown island Bus '{bus_id}'."
                )
            sources_by_root[find(bus_to_index[bus_id])].append(str(machine.machine_id))
        if component_injection_input is not None:
            for node in component_injection_input.nodes:
                if node.bus_id not in bus_to_index:
                    raise ValueError(f"Component current source references unknown island Bus {node.bus_id!r}.")
                root = find(bus_to_index[node.bus_id])
                sources_by_root[root].extend(
                    f"component:{item.component_id}:{item.terminal_role}" for item in node.contributions
                )

        records = []
        ordered_roots = sorted(buses_by_root, key=lambda root: tuple(sorted(buses_by_root[root])))
        for ordinal, root in enumerate(ordered_roots, start=1):
            bus_ids = tuple(sorted(buses_by_root[root]))
            source_ids = tuple(sorted(sources_by_root[root]))
            energized = bool(source_ids)
            island_digest = hashlib.sha256("\\0".join(bus_ids).encode("utf-8")).hexdigest()[:16]
            records.append({
                "island_id": f"island-{island_digest}",
                "ordinal": ordinal,
                "bus_ids": bus_ids,
                "branch_ids": tuple(sorted(branches_by_root[root])),
                "transformer_ids": tuple(sorted(transformers_by_root[root])),
                "shunt_ids": tuple(sorted(shunts_by_root[root])),
                "source_ids": source_ids,
                "supported_dynamic_source_present": energized,
                "source_classification": "SUPPORTED_DYNAMIC_SOURCE_PRESENT" if energized else "NO_SUPPORTED_DYNAMIC_SOURCE",
                "solve_status": "GLOBAL_SOLVE_NOT_ISLAND_SCOPED" if energized else "ZERO_VOLTAGE_POLICY_APPLIED",
                "topology_revision": network_state.topology_revision,
                "active_fault_id": (
                    str(getattr(network_state.active_fault, "fault_id", ""))
                    if network_state.active_fault is not None
                    and str(getattr(network_state.active_fault, "bus_id", "")) in bus_ids
                    else None
                ),
                "indices": tuple(sorted(index for index in range(len(reduced_bus_ids)) if find(index) == root)),
            })
        return tuple(records)

    def _calculate_branch_currents(self, bus_voltages: Mapping[str, complex]) -> Mapping[str, tuple[complex, complex]]:
        """Calculate physical two-terminal series/charging currents in per-unit.

        Transformer currents use the same complex off-nominal tap convention as
        the Y-bus stamping. Out-of-service equipment is retained as an explicit
        zero-current channel so channel identity remains stable through events.
        """
        result: dict[str, tuple[complex, complex]] = {}
        for branch in self.network_state.branches:
            branch_id = str(branch.branch_id)
            if not self.network_state.is_element_conducting(branch_id, branch.in_service):
                result[branch_id] = (0j, 0j)
                continue
            vf = complex(bus_voltages[branch.from_bus_id])
            vt = complex(bus_voltages[branch.to_bus_id])
            y = 1.0 / complex(branch.r_pu, branch.x_pu)
            charging = 0.5j * float(branch.b_pu)
            result[branch_id] = ((vf - vt) * y + charging * vf, (vt - vf) * y + charging * vt)
        for transformer in self.network_state.transformers:
            branch_id = str(transformer.branch_id)
            if not self.network_state.is_element_conducting(branch_id, transformer.in_service):
                result[branch_id] = (0j, 0j)
                continue
            vf = complex(bus_voltages[transformer.from_bus_id])
            vt = complex(bus_voltages[transformer.to_bus_id])
            y = 1.0 / complex(transformer.r_pu, transformer.x_pu)
            tap = float(transformer.tap) * np.exp(1j * float(transformer.shift))
            charging = 0.5j * float(transformer.b_pu)
            result[branch_id] = (
                (y / (abs(tap) ** 2) + charging) * vf - (y / np.conjugate(tap)) * vt,
                -(y / tap) * vf + (y + charging) * vt,
            )
        return result

    def _contract_closed_switches(
        self,
        matrix: np.ndarray,
        bus_ids: tuple[str, ...],
    ) -> tuple[np.ndarray, dict[str, int], tuple[str, ...]]:
        """Contract closed ideal-switch edges into common numerical Bus nodes."""
        parent = {bus_id: bus_id for bus_id in bus_ids}

        def find(bus_id: str) -> str:
            while parent[bus_id] != bus_id:
                parent[bus_id] = parent[parent[bus_id]]
                bus_id = parent[bus_id]
            return bus_id

        for switch_id, (from_bus, to_bus) in self.network_state.switch_connections.items():
            if not (
                self.network_state.breaker_states[switch_id]
                and self.network_state.switch_available_states[switch_id]
            ):
                continue
            first = find(from_bus)
            second = find(to_bus)
            if first != second:
                low, high = sorted((first, second))
                parent[high] = low

        roots = tuple(sorted({find(bus_id) for bus_id in bus_ids}))
        root_index = {root: index for index, root in enumerate(roots)}
        bus_to_index = {bus_id: root_index[find(bus_id)] for bus_id in bus_ids}
        reduced = np.zeros((len(roots), len(roots)), dtype=np.complex128)
        for row, row_bus in enumerate(bus_ids):
            reduced_row = bus_to_index[row_bus]
            for column, column_bus in enumerate(bus_ids):
                reduced_column = bus_to_index[column_bus]
                reduced[reduced_row, reduced_column] += matrix[row, column]
        return reduced, bus_to_index, roots

    @staticmethod
    def _apply_active_fault(
        matrix: np.ndarray,
        fault: object | None,
        bus_to_index: Mapping[str, int],
    ) -> None:
        if fault is None:
            return
        if not isinstance(fault, TransientFault):
            raise TypeError("Detached transient active_fault must be TransientFault.")
        if fault.bus_id not in bus_to_index:
            raise ValueError(f"Transient fault references unknown bus '{fault.bus_id}'.")
        impedance = complex(fault.impedance)
        if abs(impedance) <= 1e-15:
            admittance = 1e12 + 0.0j
        else:
            admittance = 1.0 / impedance
        index = bus_to_index[fault.bus_id]
        matrix[index, index] += admittance


__all__ = ["DetachedTransientNetworkState", "PreparedTransientStability", "TransientNetworkSolver"]
