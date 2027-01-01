"""
GridForge Multi-Machine Dynamic System
======================================

Coordinates multiple dynamic machine models for transient-stability
simulation.

Responsibilities
----------------
- Register dynamic machine models.
- Maintain deterministic machine ordering.
- Define the global dynamic-state layout.
- Pack machine states into one global vector.
- Unpack a global vector into machine-local states.
- Evaluate machine electrical outputs.
- Evaluate machine differential equations.

Non-responsibilities
--------------------
This module does NOT:

- perform numerical integration;
- solve the network;
- construct Y-bus;
- process simulation events;
- implement AVR/GOV/PSS;
- implement protection;
- own the simulation time loop.

The numerical integrator is provided by ``integrator.py``.

The network/algebraic solution is provided by the DAE/network layer.

The machine equations are supplied by ``machine_models.py``.

Global state
------------

For N classical machines:

    x =
    [
        δ1, ω1,
        δ2, ω2,
        ...
        δN, ωN
    ]

The layout is deterministic and is derived from machine order.

For future higher-order machine models, each machine may expose a
different ``state_size`` while the global vector remains contiguous.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import Iterable, Mapping, Sequence

import numpy as np

from .machine_models import (
    ClassicalSynchronousMachine,
    MachineElectricalOutput,
    MachineModelError,
)
from .component_contract import (
    DynamicComponent, DynamicComponentContractError, DynamicComponentEvaluation,
    DynamicComponentStageEvaluation, DynamicControlComponentStageEvaluation, DynamicStageContext,
    validate_component_evaluation, validate_initialization,
)
from .component_state_layout import DynamicComponentStateLayout


# ======================================================================
# ERRORS
# ======================================================================


class MultiMachineError(
    RuntimeError
):
    """Base exception for multi-machine errors."""


class DuplicateMachineError(
    MultiMachineError
):
    """Raised when a machine ID is duplicated."""


class UnknownMachineError(
    MultiMachineError
):
    """Raised when a machine cannot be found."""


class StateLayoutError(
    MultiMachineError
):
    """Raised when the global state layout is invalid."""


# ======================================================================
# STATE SLICE
# ======================================================================


@dataclass(frozen=True)
class MachineStateSlice:
    """
    Location of one machine's state inside the global state vector.

    Attributes
    ----------
    machine_id:
        Machine identifier.

    start:
        Inclusive global-vector index.

    stop:
        Exclusive global-vector index.
    """

    machine_id: str
    start: int
    stop: int

    @property
    def size(
        self,
    ) -> int:
        """Number of states belonging to the machine."""

        return self.stop - self.start


# ======================================================================
# MACHINE ENTRY
# ======================================================================


@dataclass(frozen=True)
class MachineEntry:
    """
    Registered machine and its global-state location.
    """

    machine: ClassicalSynchronousMachine

    state_slice: MachineStateSlice


# ======================================================================
# MULTI-MACHINE SYSTEM
# ======================================================================


class MultiMachineSystem:
    """
    Container and evaluator for multiple dynamic machines.

    Parameters
    ----------
    machines:
        Optional iterable of machine models.

    Notes
    -----
    Machine ordering is deterministic and preserved in the order of
    registration.

    The global state vector is generated from the registered machine
    models rather than from hard-coded assumptions about δ, ω, Efd,
    Pm, or PSS states.
    """

    def __init__(
        self,
        machines: Iterable[ClassicalSynchronousMachine] | None = None,
        *,
        components: Iterable[DynamicComponent] | None = None,
        machine_base_mva: Mapping[str, float] | None = None,
    ) -> None:

        self._machine_base_mva: dict[str, float] = {}
        self._machines: list[
            ClassicalSynchronousMachine
        ] = []

        self._entries: dict[
            str,
            MachineEntry,
        ] = {}

        self._state_size = 0
        self._machine_state_size = 0
        self._components: list[DynamicComponent] = []
        self._component_layout: DynamicComponentStateLayout | None = None

        if machines is not None:

            for machine in machines:

                self.add_machine(machine)
        if components is not None:
            for component in components:
                self.add_component(component)
        if machine_base_mva is not None:
            if not isinstance(machine_base_mva, Mapping):
                raise TypeError("machine_base_mva must be a mapping when supplied.")
            bases = {str(key): float(value) for key, value in machine_base_mva.items()}
            expected_machine_ids = {item.machine_id for item in self._machines}
            if set(bases) != expected_machine_ids:
                raise MultiMachineError(
                    "Machine MVA bases must cover exactly the registered machine identities."
                )
            if any(not key or not np.isfinite(value) or value <= 0.0 for key, value in bases.items()):
                raise MultiMachineError("Machine MVA bases must be positive finite values with exact identities.")
            self._machine_base_mva = bases

    # ==================================================================
    # MACHINE REGISTRATION
    # ==================================================================

    def add_machine(
        self,
        machine: ClassicalSynchronousMachine,
    ) -> None:
        """
        Register a dynamic machine.

        Machine IDs must be unique.
        """

        if not hasattr(
            machine,
            "machine_id",
        ):

            raise MultiMachineError(
                "Machine must expose "
                "machine_id."
            )

        machine_id = str(
            machine.machine_id
        )

        if machine_id in self._entries or any(item.identity.component_id == machine_id for item in self._components):

            raise DuplicateMachineError(
                f"Machine '{machine_id}' "
                "is already registered."
            )

        if not hasattr(
            machine,
            "state_size",
        ):

            raise MultiMachineError(
                f"Machine '{machine_id}' "
                "does not expose "
                "state_size."
            )

        state_size = int(
            machine.state_size
        )

        if state_size <= 0:

            raise StateLayoutError(
                f"Machine '{machine_id}' "
                "has invalid state size."
            )

        state_slice = MachineStateSlice(
            machine_id=machine_id,
            start=self._machine_state_size,
            stop=self._machine_state_size + state_size,
        )

        entry = MachineEntry(
            machine=machine,
            state_slice=state_slice,
        )

        self._machines.append(
            machine
        )

        self._entries[
            machine_id
        ] = entry

        self._machine_state_size += state_size
        self._state_size = self._machine_state_size + (0 if self._component_layout is None else self._component_layout.total_state_size)

    def add_component(self, component: DynamicComponent) -> None:
        """Register a versioned component with deterministic state ordering."""
        if not hasattr(component, "identity") or not hasattr(component, "state_descriptors") or not callable(getattr(component, "initialize", None)) or not callable(getattr(component, "evaluate", None)):
            raise MultiMachineError("component must implement identity, state_descriptors, initialize() and evaluate() from the versioned contract.")
        component_id = str(component.identity.component_id)
        registered_ids = {str(item.machine_id) for item in self._machines}
        registered_ids.update(item.identity.component_id for item in self._components)
        if not component_id.strip() or component_id in registered_ids:
            raise DuplicateMachineError(f"Dynamic component identity is empty or already registered: {component_id!r}.")
        try:
            layout = DynamicComponentStateLayout((*self._components, component))
        except DynamicComponentContractError as exc:
            raise StateLayoutError(str(exc)) from exc
        self._components.append(component)
        self._component_layout = layout
        self._state_size = self._machine_state_size + layout.total_state_size

    def remove_machine(
        self,
        machine_id: str,
    ) -> None:
        """
        Remove a machine and rebuild the global state layout.
        """

        machine_id = str(
            machine_id
        )

        if machine_id not in self._entries:

            raise UnknownMachineError(
                f"Unknown machine "
                f"'{machine_id}'."
            )

        self._machines = [
            machine
            for machine in self._machines
            if (
                machine.machine_id
                != machine_id
            )
        ]

        self._rebuild_layout()

    # ==================================================================
    # ACCESS
    # ==================================================================

    @property
    def machines(
        self,
    ) -> tuple[
        ClassicalSynchronousMachine,
        ...,
    ]:
        """Return registered machines."""

        return tuple(
            self._machines
        )

    @property
    def components(self) -> tuple[DynamicComponent, ...]:
        return tuple(self._components)

    @property
    def component_count(self) -> int:
        return len(self._components)

    @property
    def component_state_layout(self) -> DynamicComponentStateLayout | None:
        return self._component_layout

    @property
    def machine_count(
        self,
    ) -> int:
        """Return number of registered machines."""

        return len(
            self._machines
        )

    @property
    def state_size(
        self,
    ) -> int:
        """Return total global dynamic-state size."""

        return self._state_size

    @property
    def state_layout(
        self,
    ) -> tuple[
        MachineStateSlice,
        ...,
    ]:
        """Return global state layout in machine order."""

        return tuple(
            self._entries[
                machine.machine_id
            ].state_slice
            for machine in self._machines
        )

    def get_machine(
        self,
        machine_id: str,
    ) -> ClassicalSynchronousMachine:
        """Return a machine by ID."""

        try:

            return self._entries[
                str(machine_id)
            ].machine

        except KeyError as exc:

            raise UnknownMachineError(
                f"Unknown machine "
                f"'{machine_id}'."
            ) from exc

    def get_state_slice(
        self,
        machine_id: str,
    ) -> MachineStateSlice:
        """Return the global state slice for a machine."""

        try:

            return self._entries[
                str(machine_id)
            ].state_slice

        except KeyError as exc:

            raise UnknownMachineError(
                f"Unknown machine "
                f"'{machine_id}'."
            ) from exc

    # ==================================================================
    # STATE PACKING
    # ==================================================================

    def pack_states(
        self,
        machine_states: Mapping[str, np.ndarray],
        component_states: Mapping[str, Sequence[float]] | None = None,
    ) -> np.ndarray:
        """
        Pack machine-local states into one global vector.

        Parameters
        ----------
        machine_states:
            Mapping:

                machine_id -> local state vector

        Returns
        -------
        numpy.ndarray
            Global dynamic state vector.
        """

        x = np.zeros(
            self._state_size,
            dtype=float,
        )

        for machine in self._machines:

            machine_id = (
                machine.machine_id
            )

            if machine_id not in (
                machine_states
            ):

                raise StateLayoutError(
                    f"Missing state for "
                    f"machine '{machine_id}'."
                )

            local_state = (
                machine.validate_state(
                    machine_states[
                        machine_id
                    ]
                )
            )

            state_slice = (
                self.get_state_slice(
                    machine_id
                )
            )

            if local_state.size != (
                state_slice.size
            ):

                raise StateLayoutError(
                    f"State size mismatch "
                    f"for machine "
                    f"'{machine_id}'."
                )

            x[
                state_slice.start:
                state_slice.stop
            ] = local_state

        if self._components:
            if component_states is None:
                raise StateLayoutError("Contract-backed components require explicit equilibrium-validated component_states.")
            try:
                x[self._machine_state_size:] = np.asarray(self._component_layout.pack_states(component_states), dtype=float)
            except DynamicComponentContractError as exc:
                raise StateLayoutError(str(exc)) from exc
        elif component_states is not None:
            raise StateLayoutError("component_states were supplied but no components are registered.")
        return x

    def unpack_component_states(self, state: np.ndarray) -> Mapping[str, tuple[float, ...]]:
        x = self.validate_global_state(state)
        if self._component_layout is None:
            return {}
        try:
            return self._component_layout.unpack_states(x[self._machine_state_size:])
        except DynamicComponentContractError as exc:
            raise StateLayoutError(str(exc)) from exc

    def initialize_components(self, contexts: Mapping[str, DynamicStageContext]) -> Mapping[str, tuple[float, ...]]:
        if self._component_layout is None:
            if contexts:
                raise StateLayoutError("Initialization contexts supplied without registered components.")
            return {}
        expected = set(self._component_layout.component_ids)
        if set(contexts) != expected:
            raise StateLayoutError(f"Component initialization contexts must match exactly; missing={sorted(expected-set(contexts))}, extra={sorted(set(contexts)-expected)}.")
        states = {}
        for component in self._components:
            component_id = component.identity.component_id
            context = contexts[component_id]
            if not isinstance(context, DynamicStageContext):
                raise StateLayoutError(f"Invalid initialization context for {component_id}.")
            try:
                result = component.initialize(context)
                validate_initialization(component, result)
            except (DynamicComponentContractError, ValueError, TypeError) as exc:
                raise StateLayoutError(f"Component {component_id} initialization rejected: {exc}") from exc
            states[component_id] = tuple(result.state)
        return states

    def unpack_states(
        self,
        state: np.ndarray,
    ) -> dict[
        str,
        np.ndarray,
    ]:
        """
        Split a global state vector into machine-local states.
        """

        x = self.validate_global_state(
            state
        )

        result: dict[
            str,
            np.ndarray,
        ] = {}

        for machine in self._machines:

            machine_id = (
                machine.machine_id
            )

            state_slice = (
                self.get_state_slice(
                    machine_id
                )
            )

            result[
                machine_id
            ] = x[
                state_slice.start:
                state_slice.stop
            ].copy()

        return result

    def pack_current_states(
        self,
        states: Mapping[
            str,
            np.ndarray,
        ],
    ) -> np.ndarray:
        """
        Alias for explicit current-state packing.
        """

        return self.pack_states(
            states
        )

    # ==================================================================
    # INITIALIZATION
    # ==================================================================

    def initial_state(
        self,
        terminal_voltages: Mapping[
            str,
            complex,
        ],
        electrical_powers: Mapping[
            str,
            object,
        ] | None = None,
        mechanical_powers: Mapping[
            str,
            float,
        ] | None = None,
        *,
        component_contexts: Mapping[str, DynamicStageContext] | None = None,
    ) -> np.ndarray:
        """
        Build the global initial dynamic state.

        Parameters
        ----------
        terminal_voltages:
            Mapping:

                bus_id -> complex terminal voltage

        electrical_powers:
            Optional mapping:

                machine_id -> electrical power

        mechanical_powers:
            Optional mapping:

                machine_id -> mechanical power
        """

        electrical_powers = (
            {}
            if electrical_powers is None
            else electrical_powers
        )

        mechanical_powers = (
            {}
            if mechanical_powers is None
            else mechanical_powers
        )

        local_states: dict[
            str,
            np.ndarray
        ] = {}

        for machine in self._machines:

            machine_id = (
                machine.machine_id
            )

            bus_id = machine.bus_id

            if bus_id not in (
                terminal_voltages
            ):

                raise MultiMachineError(
                    f"Missing terminal "
                    f"voltage for bus "
                    f"'{bus_id}'."
                )

            local_states[
                machine_id
            ] = machine.initial_state(
                terminal_voltage=(
                    terminal_voltages[
                        bus_id
                    ]
                ),
                electrical_power=(
                    electrical_powers.get(
                        machine_id
                    )
                ),
                mechanical_power=(
                    mechanical_powers.get(
                        machine_id
                    )
                ),
            )

        component_states = (
            self.initialize_components(component_contexts or {})
            if self._components else None
        )
        return self.pack_states(local_states, component_states=component_states)

    # ==================================================================
    # ELECTRICAL OUTPUTS
    # ==================================================================

    def electrical_outputs(
        self,
        state: np.ndarray,
        terminal_voltages: Mapping[
            str,
            complex
        ],
    ) -> dict[
        str,
        MachineElectricalOutput
    ]:
        """
        Calculate electrical output of every machine.
        """

        local_states = (
            self.unpack_states(
                state
            )
        )

        outputs: dict[
            str,
            MachineElectricalOutput
        ] = {}

        for machine in self._machines:

            machine_id = (
                machine.machine_id
            )

            bus_id = machine.bus_id

            if bus_id not in (
                terminal_voltages
            ):

                raise MultiMachineError(
                    f"Missing terminal "
                    f"voltage for bus "
                    f"'{bus_id}'."
                )

            outputs[
                machine_id
            ] = machine.electrical_output(
                state=local_states[
                    machine_id
                ],
                terminal_voltage=(
                    terminal_voltages[
                        bus_id
                    ]
                ),
            )

        return outputs

    def electrical_powers(
        self,
        state: np.ndarray,
        terminal_voltages: Mapping[
            str,
            complex
        ],
    ) -> dict[
        str,
        float
    ]:
        """
        Return active electrical power Pe for every machine.
        """

        outputs = (
            self.electrical_outputs(
                state,
                terminal_voltages,
            )
        )

        return {
            machine_id:
            output.active_power
            for (
                machine_id,
                output
            ) in outputs.items()
        }

    # ==================================================================
    # DIFFERENTIAL EQUATIONS
    # ==================================================================

    def derivatives(
        self,
        state: np.ndarray,
        terminal_voltages: Mapping[
            str,
            complex
        ],
        mechanical_powers: Mapping[
            str,
            float
        ],
        *,
        machine_connection_states: Mapping[str, bool] | None = None,
        component_contexts: Mapping[str, DynamicStageContext] | None = None,
        component_evaluations: Mapping[str, DynamicComponentEvaluation] | None = None,
        component_stage_evaluation: DynamicComponentStageEvaluation | None = None,
        component_control_stage_evaluation: DynamicControlComponentStageEvaluation | None = None,
        time: float = 0.0,
    ) -> np.ndarray:
        """
        Evaluate the global machine differential equations.
        """

        x = self.validate_global_state(
            state
        )
        machine_ids = {machine.machine_id for machine in self._machines}
        if machine_connection_states is not None:
            if set(machine_connection_states) != machine_ids:
                raise MultiMachineError(
                    "Machine connection-state identities must match exactly the registered dynamic machines."
                )
            if any(type(value) is not bool for value in machine_connection_states.values()):
                raise MultiMachineError("Machine connection states must be explicit bool values.")

        local_states = (
            self.unpack_states(
                x
            )
        )

        derivative = np.zeros(
            self._state_size,
            dtype=float,
        )

        electrical_outputs = (
            self.electrical_outputs(
                state=x,
                terminal_voltages=(
                    terminal_voltages
                ),
            )
        )

        # Controller mechanical power is a stage-local replacement for the
        # static machine input. Accept it only from the exact immutable stage
        # bundle whose contexts/evaluations were supplied to this derivative.
        stage_mechanical_powers = dict(mechanical_powers)
        if component_stage_evaluation is not None and component_control_stage_evaluation is not None:
            raise MultiMachineError("Electrical and control-only component stage evidence cannot be supplied together.")
        if component_stage_evaluation is not None:
            if not isinstance(component_stage_evaluation, DynamicComponentStageEvaluation):
                raise MultiMachineError("component_stage_evaluation must use DynamicComponentStageEvaluation.")
            if not self._components:
                raise MultiMachineError("A component stage was supplied without registered dynamic components.")
            stage = component_stage_evaluation
            expected_fingerprint = hashlib.sha256(
                np.asarray(x, dtype=np.float64).tobytes()
            ).hexdigest()
            if stage.state_fingerprint != expected_fingerprint:
                raise MultiMachineError("Mechanical-power stage does not match the exact global DAE state.")
            if not np.isclose(stage.injection_input.simulation_time, time, rtol=0.0, atol=1e-12):
                raise MultiMachineError("Mechanical-power stage time does not match the derivative evaluation.")
            if any(
                dict(context.terminal_voltages_pu) != dict(terminal_voltages)
                for context in stage.component_contexts.values()
            ):
                raise MultiMachineError("Mechanical-power stage contexts do not match the exact algebraic Bus-voltage solution.")
            expected_component_ids = {item.identity.component_id for item in self._components}
            if (
                set(stage.component_contexts) != expected_component_ids
                or set(stage.component_evaluations) != expected_component_ids
                or set(component_contexts or {}) != expected_component_ids
                or set(component_evaluations or {}) != expected_component_ids
            ):
                raise MultiMachineError("Mechanical-power stage evidence must cover the exact registered component identities.")
            for component_id in expected_component_ids:
                if (
                    stage.component_contexts[component_id] is not component_contexts[component_id]
                    or stage.component_evaluations[component_id] is not component_evaluations[component_id]
                ):
                    raise MultiMachineError("Mechanical-power stage evidence differs from the component contexts/evaluations supplied to the solver.")
            injection_input = stage.injection_input
            machine_ids = {machine.machine_id for machine in self._machines}
            published_machine_ids: set[str] = set()
            component_local_states = self._component_layout.unpack_states(x[self._machine_state_size:])
            for component in self._components:
                component_id = component.identity.component_id
                context = stage.component_contexts[component_id]
                evaluation = stage.component_evaluations[component_id]
                try:
                    validate_component_evaluation(
                        component,
                        component_local_states[component_id],
                        evaluation,
                    )
                except DynamicComponentContractError as exc:
                    raise MultiMachineError(f"Component {component_id} mechanical-power stage rejected: {exc}") from exc
                for output in evaluation.mechanical_power_outputs:
                    if output.machine_id not in machine_ids:
                        raise MultiMachineError(
                            f"Component {component_id} published mechanical power for unknown machine {output.machine_id!r}."
                        )
                    if output.machine_id in published_machine_ids:
                        raise MultiMachineError(
                            f"Multiple dynamic components published mechanical power for machine {output.machine_id!r}."
                        )
                    if (
                        output.project_id != injection_input.project_id
                        or output.activation_generation != injection_input.activation_generation
                        or output.topology_revision != injection_input.topology_revision
                        or not np.isclose(output.simulation_time, injection_input.simulation_time, rtol=0.0, atol=1e-12)
                        or not np.isclose(output.system_power_base_mva, injection_input.system_power_base_mva, rtol=1e-9, atol=1e-12)
                        or context.topology_revision != injection_input.topology_revision
                        or not np.isclose(context.simulation_time, injection_input.simulation_time, rtol=0.0, atol=1e-12)
                    ):
                        raise MultiMachineError(
                            f"Component {component_id} mechanical-power output has stale or mismatched stage provenance/base."
                        )
                    published_machine_ids.add(output.machine_id)
                    machine_base = self._machine_base_mva.get(output.machine_id)
                    if machine_base is None:
                        raise MultiMachineError(
                            f"Machine {output.machine_id!r} has no exact Core MVA base for system-base mechanical-power conversion."
                        )
                    stage_mechanical_powers[output.machine_id] = (
                        output.mechanical_power_pu
                        * output.system_power_base_mva
                        / machine_base
                    )
        elif component_control_stage_evaluation is not None:
            if not isinstance(component_control_stage_evaluation, DynamicControlComponentStageEvaluation):
                raise MultiMachineError("component_control_stage_evaluation must use DynamicControlComponentStageEvaluation.")
            if component_stage_evaluation is not None:
                raise MultiMachineError("Electrical and control-only component stage evidence cannot be supplied together.")
            stage = component_control_stage_evaluation
            expected_fingerprint = hashlib.sha256(
                np.asarray(x, dtype=np.float64).tobytes()
            ).hexdigest()
            if stage.state_fingerprint != expected_fingerprint:
                raise MultiMachineError("Control-only stage does not match the exact global DAE state.")
            if not np.isclose(stage.simulation_time, time, rtol=0.0, atol=1e-12):
                raise MultiMachineError("Control-only stage time does not match the derivative evaluation.")
            if any(
                dict(context.terminal_voltages_pu) != dict(terminal_voltages)
                for context in stage.component_contexts.values()
            ):
                raise MultiMachineError("Control-only stage contexts do not match the exact algebraic Bus-voltage solution.")
            expected_component_ids = {item.identity.component_id for item in self._components}
            if (
                set(stage.component_contexts) != expected_component_ids
                or set(stage.component_evaluations) != expected_component_ids
                or set(component_contexts or {}) != expected_component_ids
                or set(component_evaluations or {}) != expected_component_ids
            ):
                raise MultiMachineError("Control-only stage evidence must cover the exact registered component identities.")
            for component_id in expected_component_ids:
                if (
                    stage.component_contexts[component_id] is not component_contexts[component_id]
                    or stage.component_evaluations[component_id] is not component_evaluations[component_id]
                ):
                    raise MultiMachineError("Control-only stage evidence differs from the component contexts/evaluations supplied to the solver.")
            machine_ids = {machine.machine_id for machine in self._machines}
            published_machine_ids: set[str] = set()
            component_local_states = self._component_layout.unpack_states(x[self._machine_state_size:])
            for component in self._components:
                component_id = component.identity.component_id
                evaluation = stage.component_evaluations[component_id]
                try:
                    validate_component_evaluation(
                        component,
                        component_local_states[component_id],
                        evaluation,
                    )
                except DynamicComponentContractError as exc:
                    raise MultiMachineError(f"Control component {component_id} evaluation rejected: {exc}") from exc
                if evaluation.terminal_outputs:
                    raise MultiMachineError("Control-only components cannot publish electrical terminal outputs.")
                for output in evaluation.mechanical_power_outputs:
                    if output.machine_id not in machine_ids:
                        raise MultiMachineError(
                            f"Control component {component_id} published mechanical power for unknown machine {output.machine_id!r}."
                        )
                    if output.machine_id in published_machine_ids:
                        raise MultiMachineError(
                            f"Multiple control components published mechanical power for machine {output.machine_id!r}."
                        )
                    if (
                        output.component_id != component_id
                        or output.project_id != stage.project_id
                        or output.activation_generation != stage.activation_generation
                        or output.topology_revision != stage.topology_revision
                        or not np.isclose(output.simulation_time, stage.simulation_time, rtol=0.0, atol=1e-12)
                        or not np.isclose(output.system_power_base_mva, stage.system_power_base_mva, rtol=1e-9, atol=1e-12)
                    ):
                        raise MultiMachineError(
                            f"Control component {component_id} mechanical-power output has mismatched stage provenance/base."
                        )
                    published_machine_ids.add(output.machine_id)
                    machine_base = self._machine_base_mva.get(output.machine_id)
                    if machine_base is None:
                        raise MultiMachineError(
                            f"Machine {output.machine_id!r} has no exact Core MVA base for system-base mechanical-power conversion."
                        )
                    stage_mechanical_powers[output.machine_id] = (
                        output.mechanical_power_pu
                        * output.system_power_base_mva
                        / machine_base
                    )
        elif any(
            evaluation.mechanical_power_outputs
            for evaluation in (component_evaluations or {}).values()
        ):
            raise MultiMachineError(
                "Mechanical-power outputs require an exact provenance-bound component stage."
            )

        for machine in self._machines:

            machine_id = (
                machine.machine_id
            )

            if machine_id not in (
                stage_mechanical_powers
            ):

                raise MultiMachineError(
                    f"Missing mechanical "
                    f"power for machine "
                    f"'{machine_id}'."
                )

            local_derivative = (
                machine.derivatives(
                    state=local_states[
                        machine_id
                    ],
                    terminal_voltage=(
                        terminal_voltages[
                            machine.bus_id
                        ]
                    ),
                    mechanical_power=(
                        stage_mechanical_powers[
                            machine_id
                        ]
                    ),
                    electrical_power=(
                        electrical_outputs[machine_id].active_power
                        if machine_connection_states is None or machine_connection_states[machine_id]
                        else 0.0
                    ),
                    time=time,
                )
            )

            state_slice = (
                self.get_state_slice(
                    machine_id
                )
            )

            derivative[
                state_slice.start:
                state_slice.stop
            ] = local_derivative

        if self._components:
            expected = set(self._component_layout.component_ids)
            supplied = set(component_contexts or {})
            if supplied != expected:
                raise MultiMachineError(f"Component stage contexts must match exactly; missing={sorted(expected-supplied)}, extra={sorted(supplied-expected)}.")
            component_state = x[self._machine_state_size:]
            local_states = self._component_layout.unpack_states(component_state)
            supplied_evaluations = None if component_evaluations is None else dict(component_evaluations)
            if supplied_evaluations is not None and set(supplied_evaluations) != expected:
                raise MultiMachineError(
                    "Component evaluations must match exactly the registered component identities."
                )
            evaluations = {}
            for component in self._components:
                component_id = component.identity.component_id
                context = component_contexts[component_id]
                if not isinstance(context, DynamicStageContext):
                    raise MultiMachineError(f"Invalid stage context for component {component_id}.")
                try:
                    if supplied_evaluations is None:
                        evaluation = component.evaluate(context, local_states[component_id])
                    else:
                        evaluation = supplied_evaluations[component_id]
                    if not isinstance(evaluation, DynamicComponentEvaluation):
                        raise DynamicComponentContractError("Stage evaluation has an invalid type.")
                    validate_component_evaluation(component, local_states[component_id], evaluation)
                    evaluations[component_id] = evaluation
                except (DynamicComponentContractError, ValueError, TypeError) as exc:
                    raise MultiMachineError(f"Component {component_id} evaluation rejected: {exc}") from exc
            try:
                derivative[self._machine_state_size:] = np.asarray(self._component_layout.assemble_derivatives(component_state, evaluations), dtype=float)
            except DynamicComponentContractError as exc:
                raise MultiMachineError(f"Component derivative assembly rejected: {exc}") from exc
        elif component_contexts or component_evaluations:
            raise MultiMachineError("Component stage data supplied without registered components.")

        if not np.all(
            np.isfinite(
                derivative
            )
        ):

            raise MultiMachineError(
                "Global derivative "
                "contains non-finite "
                "values."
            )

        return derivative

    # ==================================================================
    # VALIDATION
    # ==================================================================

    def validate_global_state(
        self,
        state: np.ndarray,
    ) -> np.ndarray:
        """
        Validate the complete global dynamic-state vector.
        """

        x = np.asarray(
            state,
            dtype=float,
        )

        if x.ndim != 1:

            raise StateLayoutError(
                "Global state must be "
                "one-dimensional."
            )

        if x.size != (
            self._state_size
        ):

            raise StateLayoutError(
                "Global state size "
                f"must be {self._state_size}; "
                f"received {x.size}."
            )

        if not np.all(
            np.isfinite(x)
        ):

            raise StateLayoutError(
                "Global state contains "
                "non-finite values."
            )

        return x

    # ==================================================================
    # INTERNAL
    # ==================================================================

    def _rebuild_layout(
        self,
    ) -> None:
        """
        Rebuild state slices after machine removal.
        """

        self._entries.clear()

        offset = 0

        for machine in self._machines:

            machine_id = (
                machine.machine_id
            )

            state_size = int(
                machine.state_size
            )

            state_slice = (
                MachineStateSlice(
                    machine_id=machine_id,
                    start=offset,
                    stop=(
                        offset
                        + state_size
                    ),
                )
            )

            self._entries[
                machine_id
            ] = MachineEntry(
                machine=machine,
                state_slice=state_slice,
            )

            offset += state_size

        self._machine_state_size = offset
        self._state_size = offset + (0 if self._component_layout is None else self._component_layout.total_state_size)


# ======================================================================
# CONVENIENCE FACTORY
# ======================================================================


def create_multimachine_system(
    machines: Iterable[
        ClassicalSynchronousMachine
    ],
) -> MultiMachineSystem:
    """
    Construct a MultiMachineSystem from an iterable of machines.
    """

    return MultiMachineSystem(
        machines=machines
    )


__all__ = [
    "MultiMachineError",
    "DuplicateMachineError",
    "UnknownMachineError",
    "StateLayoutError",
    "MachineStateSlice",
    "MachineEntry",
    "MultiMachineSystem",
    "create_multimachine_system",
]
