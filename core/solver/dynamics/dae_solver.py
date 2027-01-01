"""
GridForge Dynamic Algebraic Equation Solver
===========================================

Author:
    Subhendu Mishra

File:
    core/solver/dynamics/dae_solver.py

Purpose
-------
Low-level coordinator for differential-algebraic dynamic systems.

The DAE is represented as:

    dx/dt = f(x, V, u, t)

    0 = g(x, V, u, t)

Responsibilities
----------------
- coordinate differential and algebraic portions;
- request algebraic network solutions;
- evaluate dynamic-machine derivatives;
- perform numerical integration through Integrator;
- expose a clean low-level DAE interface.

Non-responsibilities
--------------------
- machine equations
- swing equations
- AVR / governor / PSS
- protection
- event semantics
- Y-bus construction
- power-flow formulation
- complete transient-stability study
- result storage

The complete derivative contract is:

    derivative(state, time) -> dx/dt

This contract is intentionally identical to the Integrator contract.

The DAE solver therefore preserves both state and time through every
integration stage.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
import hashlib
from typing import Callable, Mapping
from types import MappingProxyType

import numpy as np

from .integrator import Integrator
from .multimachine import MultiMachineSystem
from .component_contract import (
    DynamicAlgebraicInjectionInput,
    DynamicComponentStageEvaluation,
    DynamicControlComponentStageEvaluation,
    DynamicStageContext,
    DynamicAlgebraicInjectionResult,
)


# ======================================================================
# TYPES
# ======================================================================

@dataclass(frozen=True, slots=True)
class AlgebraicNetworkSolution:
    """Quality-checked algebraic network solution for one DAE evaluation."""

    bus_voltages: Mapping[str, complex]
    status: str
    accepted: bool
    quality_verified: bool
    solver_name: str
    absolute_residual_norm: float | None = None
    normalized_residual: float | None = None
    residual_tolerance: float | None = None
    condition_number: float | None = None
    condition_limit: float | None = None
    bus_ids: tuple[str, ...] = ()
    topology_revision: int | None = None
    simulation_time: float | None = None
    source_ids: tuple[str, ...] = ()
    active_fault_id: str | None = None
    active_fault_bus_id: str | None = None
    active_fault_type: str | None = None
    study_provenance: Mapping[str, object] = field(default_factory=dict)
    branch_currents: Mapping[str, tuple[complex, complex]] = field(default_factory=dict)
    switch_states: Mapping[str, bool] = field(default_factory=dict)
    switch_availability_states: Mapping[str, bool] = field(default_factory=dict)
    diagnostics: tuple[str, ...] = ()
    equipment_states: Mapping[str, bool] = field(default_factory=dict)
    component_injection_result: DynamicAlgebraicInjectionResult | None = None
    coupling_iterations: int | None = None
    coupling_residual: float | None = None
    coupling_tolerance: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.branch_currents, Mapping) or not isinstance(self.switch_states, Mapping) or not isinstance(self.switch_availability_states, Mapping) or not isinstance(self.equipment_states, Mapping):
            raise TypeError("Algebraic electrical channels must be mappings.")
        voltages = {str(key): complex(value) for key, value in self.bus_voltages.items()}
        for bus_id, value in voltages.items():
            if not (np.isfinite(value.real) and np.isfinite(value.imag)):
                raise ValueError(f"Algebraic solution contains non-finite voltage at bus '{bus_id}'.")
        if self.accepted and self.status not in {"ACCEPTED", "UNVERIFIED"}:
            raise ValueError("Accepted algebraic solutions must have ACCEPTED or UNVERIFIED status.")
        if self.quality_verified and self.status == "UNVERIFIED":
            raise ValueError("UNVERIFIED algebraic solutions cannot claim verified quality.")
        known_statuses = {"ACCEPTED", "UNVERIFIED", "SINGULAR", "ILL_CONDITIONED", "RESIDUAL_REJECTED", "NON_FINITE"}
        if self.status not in known_statuses:
            raise ValueError(f"Unsupported algebraic solution status {self.status!r}.")
        if self.accepted != (self.status in {"ACCEPTED", "UNVERIFIED"}):
            raise ValueError("Algebraic acceptance flag does not match its solution status.")
        if self.quality_verified and self.status == "ACCEPTED":
            required = (
                self.absolute_residual_norm,
                self.normalized_residual,
                self.residual_tolerance,
                self.condition_number,
                self.condition_limit,
            )
            if any(value is None for value in required):
                raise ValueError("Verified ACCEPTED solutions require residual and conditioning evidence.")
            if self.normalized_residual > self.residual_tolerance:
                raise ValueError("Verified ACCEPTED solution exceeds its normalized residual tolerance.")
            if self.condition_number > self.condition_limit:
                raise ValueError("Verified ACCEPTED solution exceeds its condition-number limit.")
        if self.residual_tolerance is not None and float(self.residual_tolerance) <= 0.0:
            raise ValueError("residual_tolerance must be positive.")
        if self.condition_limit is not None and float(self.condition_limit) <= 1.0:
            raise ValueError("condition_limit must be greater than one.")
        for name in ("absolute_residual_norm", "normalized_residual", "residual_tolerance", "condition_limit"):
            value = getattr(self, name)
            if value is None:
                continue
            numeric = float(value)
            allow_infinite_residual = (
                name in {"absolute_residual_norm", "normalized_residual"}
                and self.status in {"RESIDUAL_REJECTED", "ILL_CONDITIONED"}
                and np.isinf(numeric)
            )
            if numeric < 0.0 or np.isnan(numeric) or (not np.isfinite(numeric) and not allow_infinite_residual):
                raise ValueError(f"{name} must be non-negative and finite except for rejected residual diagnostics.")
        if self.condition_number is not None:
            condition = float(self.condition_number)
            if np.isnan(condition) or condition < 0.0 or (np.isinf(condition) and self.status != "SINGULAR"):
                raise ValueError("condition_number must be non-negative and finite except for SINGULAR status.")
        if self.normalized_residual is not None and self.residual_tolerance is None:
            raise ValueError("A normalized residual requires an acceptance tolerance.")
        if self.topology_revision is not None and (not isinstance(self.topology_revision, int) or self.topology_revision < 0):
            raise ValueError("topology_revision must be a non-negative integer.")
        if self.simulation_time is not None and not np.isfinite(float(self.simulation_time)):
            raise ValueError("simulation_time must be finite.")
        coupling_values = (self.coupling_iterations, self.coupling_residual, self.coupling_tolerance)
        if all(value is None for value in coupling_values):
            pass
        elif any(value is None for value in coupling_values):
            raise ValueError("Coupled algebraic evidence must provide iterations, residual and tolerance together.")
        else:
            if isinstance(self.coupling_iterations, bool) or not isinstance(self.coupling_iterations, int) or self.coupling_iterations <= 0:
                raise ValueError("Coupled algebraic iteration count must be a positive integer.")
            coupling_residual = float(self.coupling_residual)
            coupling_tolerance = float(self.coupling_tolerance)
            if not np.isfinite(coupling_residual) or coupling_residual < 0.0 or not np.isfinite(coupling_tolerance) or coupling_tolerance <= 0.0:
                raise ValueError("Coupled algebraic residual and tolerance must be finite and within valid domains.")
            if self.accepted and coupling_residual > coupling_tolerance:
                raise ValueError("An accepted coupled algebraic solution cannot exceed its coupling tolerance.")
            object.__setattr__(self, "coupling_residual", coupling_residual)
            object.__setattr__(self, "coupling_tolerance", coupling_tolerance)
        if self.component_injection_result is not None:
            result = self.component_injection_result
            if not isinstance(result, DynamicAlgebraicInjectionResult):
                raise TypeError("component_injection_result must use DynamicAlgebraicInjectionResult.")
            if self.simulation_time is None or not np.isclose(result.simulation_time, float(self.simulation_time), rtol=0.0, atol=1e-12):
                raise ValueError("Component injection result time must match the algebraic solution time.")
            source_revision = self.study_provenance.get("source_revision") if isinstance(self.study_provenance, Mapping) else None
            if source_revision is None or len(tuple(source_revision)) != 4 or result.source_revision != tuple(source_revision) or result.topology_revision != tuple(source_revision)[1]:
                raise ValueError("Component injection result source/topology revision must match the algebraic solution provenance.")
            if result.accepted != self.accepted or dict(result.bus_voltages) != voltages:
                raise ValueError("Component injection result acceptance and Bus voltages must match the algebraic solution.")
        object.__setattr__(self, "bus_voltages", MappingProxyType(voltages))
        object.__setattr__(self, "bus_ids", tuple(str(value) for value in self.bus_ids))
        object.__setattr__(self, "source_ids", tuple(str(value) for value in self.source_ids))
        branch_currents = {}
        for branch_id, pair in self.branch_currents.items():
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                raise ValueError(f"Branch current '{branch_id}' must contain from-end and to-end complex currents.")
            values = (complex(pair[0]), complex(pair[1]))
            if any(not (np.isfinite(item.real) and np.isfinite(item.imag)) for item in values):
                raise ValueError(f"Branch current '{branch_id}' contains a non-finite value.")
            branch_currents[str(branch_id)] = values
        switch_states = {str(key): value for key, value in self.switch_states.items()}
        availability = {str(key): value for key, value in self.switch_availability_states.items()}
        equipment_states = {str(key): value for key, value in self.equipment_states.items()}
        if any(type(value) is not bool for value in (*switch_states.values(), *availability.values(), *equipment_states.values())):
            raise TypeError("Transient switch conduction and availability samples must be explicit booleans.")
        if set(switch_states) != set(availability):
            raise ValueError("Transient switch conduction and availability samples must cover identical identities.")
        object.__setattr__(self, "study_provenance", MappingProxyType(dict(self.study_provenance)))
        object.__setattr__(self, "branch_currents", MappingProxyType(branch_currents))
        object.__setattr__(self, "switch_states", MappingProxyType(switch_states))
        object.__setattr__(self, "switch_availability_states", MappingProxyType(availability))
        object.__setattr__(self, "equipment_states", MappingProxyType(equipment_states))
        object.__setattr__(self, "diagnostics", tuple(str(value) for value in self.diagnostics))


ComponentContextProvider = Callable[[str, np.ndarray, float, Mapping[str, complex]], DynamicStageContext]


NetworkSolver = Callable[..., Mapping[str, complex] | AlgebraicNetworkSolution]

ComponentInjectionProvider = Callable[
    [np.ndarray, float, Mapping[str, complex]],
    DynamicComponentStageEvaluation,
]

ComponentControlStageProvider = Callable[
    [np.ndarray, float, Mapping[str, complex]],
    DynamicControlComponentStageEvaluation,
]

MechanicalPowerMap = Mapping[
    str,
    float,
]


# ======================================================================
# ERRORS
# ======================================================================


class DAESolverError(RuntimeError):
    """Base exception for DAE-solver errors."""


class DAEConfigurationError(DAESolverError):
    """Raised when the DAE solver is incorrectly configured."""


class DAEAlgebraicError(DAESolverError):
    """Raised when the algebraic network solution fails."""


class DAENumericalError(DAESolverError):
    """Raised when numerical evaluation or integration fails."""


# ======================================================================
# DAE SOLUTION
# ======================================================================


@dataclass(frozen=True)
class DAESolution:
    """
    Result of one complete DAE evaluation.

    Attributes
    ----------
    state:
        Global dynamic state.

    terminal_voltages:
        Algebraic network solution.

    derivatives:
        Dynamic-state derivative dx/dt.

    time:
        Simulation time.
    """

    state: np.ndarray

    terminal_voltages: dict[str, complex]

    derivatives: np.ndarray

    time: float
    algebraic_quality: AlgebraicNetworkSolution | None = None

    def __post_init__(self) -> None:
        state = np.asarray(
            self.state,
            dtype=float,
        ).copy()

        derivatives = np.asarray(
            self.derivatives,
            dtype=float,
        ).copy()

        time = float(self.time)

        if not np.isfinite(time):
            raise ValueError(
                "DAESolution time must be finite."
            )
        if self.algebraic_quality is not None and self.algebraic_quality.simulation_time is not None:
            if not np.isclose(self.algebraic_quality.simulation_time, time, rtol=0.0, atol=1e-12):
                raise ValueError("DAESolution algebraic quality time must match the DAE sample time.")

        state.setflags(write=False)
        derivatives.setflags(write=False)

        object.__setattr__(
            self,
            "state",
            state,
        )

        object.__setattr__(
            self,
            "derivatives",
            derivatives,
        )

        object.__setattr__(
            self,
            "terminal_voltages",
            dict(self.terminal_voltages),
        )

        object.__setattr__(
            self,
            "time",
            time,
        )


# ======================================================================
# DAE SOLVER
# ======================================================================


class DAESolver:
    """
    Differential-algebraic system coordinator.

    Parameters
    ----------
    machine_system:
        MultiMachineSystem containing dynamic machine models.

    network_solver:
        Algebraic network-solution callback.

        Required signature:

            network_solver(state, time)
                -> {bus_id: complex_voltage}

    mechanical_powers:
        External mechanical-power input for every machine.

    integrator:
        Numerical Integrator.

    Important
    ---------
    The DAE solver does not alter the Integrator contract.

    The Integrator owns numerical time advancement.

    The DAE solver supplies a derivative callback with the exact
    signature:

        derivative(state, time) -> dx/dt

    Consequently RK4 receives the correct intermediate times:

        t
        t + dt/2
        t + dt/2
        t + dt
    """

    def __init__(
        self,
        machine_system: MultiMachineSystem,
        network_solver: NetworkSolver,
        mechanical_powers: MechanicalPowerMap,
        *,
        integrator: Integrator,
        machine_connection_state: Callable[[str], bool] | None = None,
        component_context_provider: ComponentContextProvider | None = None,
        component_injection_provider: ComponentInjectionProvider | None = None,
        component_control_stage_provider: ComponentControlStageProvider | None = None,
        initial_bus_voltages_pu: Mapping[str, complex] | None = None,
        coupling_tolerance: float = 1e-8,
        coupling_max_iterations: int = 30,
        coupling_relaxation: float = 0.5,
        accepted_step_observer: Callable[[DAESolution, DynamicComponentStageEvaluation | DynamicControlComponentStageEvaluation | None, float, float], None] | None = None,
    ) -> None:

        if not isinstance(
            machine_system,
            MultiMachineSystem,
        ):
            raise DAEConfigurationError(
                "machine_system must be "
                "a MultiMachineSystem."
            )

        if not callable(network_solver):
            raise DAEConfigurationError(
                "network_solver must be callable."
            )

        if not isinstance(
            integrator,
            Integrator,
        ):
            raise DAEConfigurationError(
                "integrator must be "
                "an Integrator instance."
            )

        self.machine_system = machine_system
        self.network_solver = network_solver
        self.mechanical_powers = dict(
            mechanical_powers
        )
        # When network_solver is the bound TransientNetworkRuntime.solve
        # method, use the same detached event-state authority for rotor
        # electrical-power gating. An explicit callback remains available
        # for wrappers/composition roots that adapt the solver callable.
        inferred_connection_state = getattr(
            getattr(network_solver, "__self__", None),
            "is_machine_connected",
            None,
        )
        self.machine_connection_state = (
            machine_connection_state
            if machine_connection_state is not None
            else inferred_connection_state
        )
        if self.machine_connection_state is not None and not callable(self.machine_connection_state):
            raise DAEConfigurationError("machine_connection_state must be callable when supplied.")
        self.integrator = integrator
        if accepted_step_observer is not None and not callable(accepted_step_observer):
            raise DAEConfigurationError("accepted_step_observer must be callable when supplied.")
        self.accepted_step_observer = accepted_step_observer
        self._last_component_stage_evaluation = None
        self._active_step_interval_s: float | None = None
        self._active_step_start_time_s: float | None = None
        self._active_step_start_state: np.ndarray | None = None
        self.component_context_provider = component_context_provider
        if component_context_provider is not None and not callable(component_context_provider):
            raise DAEConfigurationError("component_context_provider must be callable when supplied.")
        self.component_injection_provider = component_injection_provider
        if component_injection_provider is not None and not callable(component_injection_provider):
            raise DAEConfigurationError("component_injection_provider must be callable when supplied.")
        self.component_control_stage_provider = component_control_stage_provider
        if component_control_stage_provider is not None and not callable(component_control_stage_provider):
            raise DAEConfigurationError("component_control_stage_provider must be callable when supplied.")
        if component_injection_provider is not None and component_control_stage_provider is not None:
            raise DAEConfigurationError("Select either the electrical-injection stage provider or the control-only stage provider, not both.")
        self.initial_bus_voltages_pu = {
            str(bus_id): complex(value)
            for bus_id, value in (initial_bus_voltages_pu or {}).items()
        }
        if any(not bus_id or not np.isfinite(value.real) or not np.isfinite(value.imag)
               for bus_id, value in self.initial_bus_voltages_pu.items()):
            raise DAEConfigurationError("Initial component-coupling Bus voltages must have exact identities and finite values.")
        if self.machine_system.component_count:
            if self.component_injection_provider is not None:
                if self.component_context_provider is None:
                    raise DAEConfigurationError(
                        "Electrical component coupling requires component_context_provider."
                    )
                if not self.initial_bus_voltages_pu:
                    raise DAEConfigurationError(
                        "Electrical component coupling requires a complete Power Flow Bus-voltage seed."
                    )
            elif self.component_control_stage_provider is None:
                raise DAEConfigurationError(
                    "Heterogeneous DAE execution requires an electrical-injection or control-only stage provider."
                )
        elif self.component_injection_provider is not None or self.component_control_stage_provider is not None:
            raise DAEConfigurationError("A component stage provider was supplied without registered dynamic components.")
        self.coupling_tolerance = float(coupling_tolerance)
        if not np.isfinite(self.coupling_tolerance) or self.coupling_tolerance <= 0.0:
            raise DAEConfigurationError("coupling_tolerance must be positive and finite.")
        if isinstance(coupling_max_iterations, bool) or not isinstance(coupling_max_iterations, int) or coupling_max_iterations <= 0:
            raise DAEConfigurationError("coupling_max_iterations must be a positive integer.")
        self.coupling_max_iterations = coupling_max_iterations
        self.coupling_relaxation = float(coupling_relaxation)
        if not np.isfinite(self.coupling_relaxation) or not 0.0 < self.coupling_relaxation <= 1.0:
            raise DAEConfigurationError("coupling_relaxation must be finite and in (0, 1].")

        self._validate_configuration()

    # ==================================================================
    # PROPERTIES
    # ==================================================================

    @property
    def active_step_interval_s(self) -> float | None:
        """Return the host step interval visible to same-stage sampled components."""
        return self._active_step_interval_s

    @property
    def active_step_start_time_s(self) -> float | None:
        """Return the committed time from which the current DAE step started."""
        return self._active_step_start_time_s

    @property
    def active_step_start_state(self) -> np.ndarray | None:
        """Return a detached read-only copy of the current step's accepted start state."""
        if self._active_step_start_state is None:
            return None
        snapshot = self._active_step_start_state.copy()
        snapshot.setflags(write=False)
        return snapshot

    @property
    def state_size(self) -> int:
        """Return the total number of dynamic states."""

        return self.machine_system.state_size

    @property
    def machines(self):
        """Return registered dynamic machines."""

        return self.machine_system.machines

    # ==================================================================
    # ALGEBRAIC SOLUTION
    # ==================================================================

    def solve_algebraic_result(
        self,
        state: np.ndarray,
        time: float,
    ) -> AlgebraicNetworkSolution:
        """Return a quality-checked network solution, including same-stage coupling when required."""
        state = self.machine_system.validate_global_state(state)
        time = self._validate_time(time)
        if self.component_injection_provider is not None:
            return self._solve_coupled_algebraic_result(state, time)
        try:
            result = self.network_solver(state, time)
        except Exception as exc:
            raise DAEAlgebraicError(
                f"Algebraic network solution failed at t={time:.12g} s: {exc}"
            ) from exc
        return self._coerce_algebraic_solution(result, time)

    def _coerce_algebraic_solution(
        self,
        result: Mapping[str, complex] | AlgebraicNetworkSolution,
        time: float,
    ) -> AlgebraicNetworkSolution:
        if isinstance(result, AlgebraicNetworkSolution):
            solution = result
            if solution.simulation_time is not None and not np.isclose(
                solution.simulation_time, time, rtol=0.0, atol=1e-12
            ):
                raise DAEAlgebraicError(
                    "Algebraic quality record time does not match the DAE evaluation time."
                )
            if not solution.accepted:
                context = (
                    f"status={solution.status}, buses={solution.bus_ids}, "
                    f"topology_revision={solution.topology_revision}, "
                    f"source_ids={solution.source_ids}, active_fault_id={solution.active_fault_id}, "
                    f"active_fault_type={solution.active_fault_type}, active_fault_bus_id={solution.active_fault_bus_id}, "
                    f"study_provenance={dict(solution.study_provenance)}, "
                    f"residual={solution.normalized_residual}, "
                    f"condition_number={solution.condition_number}"
                )
                details = "; ".join(solution.diagnostics)
                raise DAEAlgebraicError(
                    f"Algebraic network solution rejected at t={time:.12g} s ({context}). {details}"
                )
        else:
            if result is None or not isinstance(result, Mapping):
                raise DAEAlgebraicError("network_solver must return a voltage mapping or AlgebraicNetworkSolution.")
            try:
                voltages = {str(bus_id): complex(value) for bus_id, value in result.items()}
            except Exception as exc:
                raise DAEAlgebraicError("Invalid algebraic network-solver result.") from exc
            solution = AlgebraicNetworkSolution(
                bus_voltages=voltages,
                status="UNVERIFIED",
                accepted=True,
                quality_verified=False,
                solver_name=getattr(self.network_solver, "__qualname__", type(self.network_solver).__name__),
                bus_ids=tuple(voltages),
                simulation_time=time,
                diagnostics=("Legacy mapping callback supplied no assembled matrix/source residual or conditioning evidence.",),
            )
        self._validate_required_buses(dict(solution.bus_voltages))
        return solution

    def _solve_coupled_stage(
        self,
        state: np.ndarray,
        time: float,
    ) -> tuple[AlgebraicNetworkSolution, DynamicComponentStageEvaluation]:
        """Solve component currents and Bus voltages to a bounded fixed-point tolerance.

        Every iteration evaluates components at the current complete Bus-voltage
        iterate, solves the algebraic network with those exact typed injections,
        and compares the resulting Bus voltages with the iterate that generated
        the injection. A stage is rejected if the bounded iteration does not
        converge; no unconverged voltage/current pair reaches the integrator.
        """
        if self.component_injection_provider is None:
            raise DAEConfigurationError("Component injection provider is unavailable.")
        guess = dict(self.initial_bus_voltages_pu)
        if not guess:
            raise DAEConfigurationError("Component coupling has no Power Flow voltage seed.")
        for iteration in range(1, self.coupling_max_iterations + 1):
            try:
                stage_evaluation = self.component_injection_provider(
                    state.copy(),
                    time,
                    MappingProxyType(dict(guess)),
                )
                if not isinstance(stage_evaluation, DynamicComponentStageEvaluation):
                    raise TypeError("Component provider returned an invalid unified stage evaluation.")
                injection_input = stage_evaluation.injection_input
                state_fingerprint = hashlib.sha256(
                    np.asarray(state, dtype=np.float64).tobytes()
                ).hexdigest()
                if stage_evaluation.state_fingerprint != state_fingerprint:
                    raise ValueError("Component stage evaluation does not match the exact DAE global state.")
                expected_voltage_iterate = dict(guess)
                if any(
                    dict(context.terminal_voltages_pu) != expected_voltage_iterate
                    for context in stage_evaluation.component_contexts.values()
                ):
                    raise ValueError("Component stage evaluations were not calculated from the exact current Bus-voltage iterate.")
                if not np.isclose(injection_input.simulation_time, time, rtol=0.0, atol=1e-12):
                    raise ValueError("Component injection input time does not match the DAE stage.")
                if set(stage_evaluation.component_evaluations) != {
                    component.identity.component_id for component in self.machine_system.components
                }:
                    raise ValueError("Unified component stage evaluation does not cover the exact registered component identities.")
                raw_result = self.network_solver(state, time, injection_input)
            except Exception as exc:
                raise DAEAlgebraicError(
                    f"Coupled component/network evaluation failed at t={time:.12g} s, iteration {iteration}: {exc}"
                ) from exc
            solution = self._coerce_algebraic_solution(raw_result, time)
            if solution.component_injection_result is None:
                raise DAEAlgebraicError(
                    "Network solver did not return component-injection result evidence for the supplied stage input."
                )
            if solution.component_injection_result.input_fingerprint != injection_input.fingerprint:
                raise DAEAlgebraicError(
                    "Network solver component-injection result fingerprint does not match the exact stage input."
                )
            solved = dict(solution.bus_voltages)
            if set(solved) != set(guess):
                raise DAEAlgebraicError(
                    "Coupled algebraic iteration changed the exact Bus identity set."
                )
            residual = max(
                (
                    abs(solved[bus_id] - guess[bus_id])
                    / max(1.0, abs(solved[bus_id]), abs(guess[bus_id]))
                    for bus_id in guess
                ),
                default=0.0,
            )
            if not np.isfinite(residual):
                raise DAEAlgebraicError("Coupled algebraic voltage residual is non-finite.")
            if residual <= self.coupling_tolerance:
                # Re-evaluate components at the solved Bus-voltage map. The
                # first evaluation generated the injection that produced this
                # solution, so its derivatives belong to the prior voltage guess.
                final_voltage_iterate = MappingProxyType(dict(solved))
                try:
                    final_stage_evaluation = self.component_injection_provider(
                        state.copy(), time, final_voltage_iterate
                    )
                    if not isinstance(final_stage_evaluation, DynamicComponentStageEvaluation):
                        raise TypeError("Final component provider returned an invalid unified stage evaluation.")
                    final_injection_input = final_stage_evaluation.injection_input
                    if final_stage_evaluation.state_fingerprint != state_fingerprint:
                        raise ValueError("Final component evaluation does not match the exact DAE global state.")
                    if any(
                        dict(context.terminal_voltages_pu) != dict(final_voltage_iterate)
                        for context in final_stage_evaluation.component_contexts.values()
                    ):
                        raise ValueError("Final component derivatives were not evaluated at the converged Bus-voltage iterate.")
                    if not np.isclose(final_injection_input.simulation_time, time, rtol=0.0, atol=1e-12):
                        raise ValueError("Final component injection time does not match the DAE stage.")
                    if set(final_stage_evaluation.component_evaluations) != {
                        component.identity.component_id for component in self.machine_system.components
                    }:
                        raise ValueError("Final component stage evaluation does not cover the exact registered component identities.")
                    final_raw_result = self.network_solver(state, time, final_injection_input)
                except Exception as exc:
                    raise DAEAlgebraicError(
                        f"Final coupled component/network evaluation failed at t={time:.12g} s: {exc}"
                    ) from exc
                final_solution = self._coerce_algebraic_solution(final_raw_result, time)
                if final_solution.component_injection_result is None:
                    raise DAEAlgebraicError("Final network solve did not return component-injection result evidence.")
                if final_solution.component_injection_result.input_fingerprint != final_injection_input.fingerprint:
                    raise DAEAlgebraicError("Final network solve component-injection evidence does not match the final stage input.")
                final_solved = dict(final_solution.bus_voltages)
                if set(final_solved) != set(final_voltage_iterate):
                    raise DAEAlgebraicError("Final coupled algebraic solve changed the exact Bus identity set.")
                final_residual = max(
                    (
                        abs(final_solved[bus_id] - final_voltage_iterate[bus_id])
                        / max(1.0, abs(final_solved[bus_id]), abs(final_voltage_iterate[bus_id]))
                        for bus_id in final_voltage_iterate
                    ),
                    default=0.0,
                )
                if not np.isfinite(final_residual) or final_residual > self.coupling_tolerance:
                    raise DAEAlgebraicError(
                        f"Final coupled component/network stage rejected at t={time:.12g} s: "
                        f"final voltage-current residual {final_residual:.6g} exceeds "
                        f"tolerance {self.coupling_tolerance:.6g}."
                    )
                accepted_solution = replace(
                    final_solution,
                    coupling_iterations=iteration + 1,
                    coupling_residual=float(final_residual),
                    coupling_tolerance=self.coupling_tolerance,
                )
                return accepted_solution, final_stage_evaluation
            relaxation = self.coupling_relaxation
            guess = {
                bus_id: (1.0 - relaxation) * guess[bus_id] + relaxation * solved[bus_id]
                for bus_id in guess
            }
        raise DAEAlgebraicError(
            f"Coupled component/network stage rejected at t={time:.12g} s: "
            f"voltage-current iteration did not converge within {self.coupling_max_iterations} iterations "
            f"(tolerance={self.coupling_tolerance:.6g}, last_residual={residual:.6g}). "
            "The integrator step is not accepted."
        )

    def _solve_coupled_algebraic_result(
        self,
        state: np.ndarray,
        time: float,
    ) -> AlgebraicNetworkSolution:
        """Compatibility boundary returning only the converged algebraic record."""
        return self._solve_coupled_stage(state, time)[0]

    def refresh_component_coupling_seed(
        self,
        bus_voltages_pu: Mapping[str, complex],
    ) -> None:
        """Replace the next component-coupling seed with an accepted event-boundary solution."""
        if self.component_injection_provider is None:
            return
        try:
            refreshed = {str(bus_id): complex(value) for bus_id, value in bus_voltages_pu.items()}
        except Exception as exc:
            raise DAEConfigurationError("Event-boundary coupling seed must be a finite Bus-voltage mapping.") from exc
        if set(refreshed) != set(self.initial_bus_voltages_pu):
            raise DAEConfigurationError(
                "Event-boundary coupling seed must preserve the exact prepared Network Bus identity set."
            )
        if any(
            not bus_id or not np.isfinite(value.real) or not np.isfinite(value.imag)
            for bus_id, value in refreshed.items()
        ):
            raise DAEConfigurationError("Event-boundary coupling seed contains an invalid Bus identity or non-finite voltage.")
        self.initial_bus_voltages_pu = refreshed

    def solve_algebraic(
        self,
        state: np.ndarray,
        time: float,
    ) -> dict[str, complex]:
        """Compatibility API returning only bus voltages."""
        return dict(self.solve_algebraic_result(state, time).bus_voltages)

    # ==================================================================
    # DIFFERENTIAL SOLUTION
    # ==================================================================

    def derivatives(
        self,
        state: np.ndarray,
        time: float,
    ) -> np.ndarray:
        """
        Evaluate:

            dx/dt = f(x, V, u, t)

        The algebraic network is solved first, then the resulting
        terminal voltages are supplied to MultiMachineSystem.
        """

        state = (
            self.machine_system.validate_global_state(
                state
            )
        )

        time = self._validate_time(time)

        algebraic_solution, derivatives = self._evaluate_stage(state, time)
        return derivatives

    def _evaluate_stage(
        self,
        state: np.ndarray,
        time: float,
    ) -> tuple[AlgebraicNetworkSolution, np.ndarray]:
        """Evaluate algebraic and differential equations from one shared component-stage bundle."""
        component_stage = None
        control_component_stage = None
        if self.component_injection_provider is not None:
            algebraic_solution, component_stage = self._solve_coupled_stage(state, time)
            component_contexts = component_stage.component_contexts
            component_evaluations = component_stage.component_evaluations
        else:
            algebraic_solution = self.solve_algebraic_result(state, time)
            voltages = dict(algebraic_solution.bus_voltages)
            if self.component_control_stage_provider is not None:
                try:
                    control_component_stage = self.component_control_stage_provider(
                        state.copy(), time, MappingProxyType(dict(voltages))
                    )
                    if not isinstance(control_component_stage, DynamicControlComponentStageEvaluation):
                        raise TypeError("Control-stage provider returned an invalid control-only stage evaluation.")
                    expected_fingerprint = hashlib.sha256(
                        np.asarray(state, dtype=np.float64).tobytes()
                    ).hexdigest()
                    if control_component_stage.state_fingerprint != expected_fingerprint:
                        raise ValueError("Control-only stage does not match the exact DAE global state.")
                    if not np.isclose(control_component_stage.simulation_time, time, rtol=0.0, atol=1e-12):
                        raise ValueError("Control-only stage time does not match the DAE stage.")
                    expected_ids = {component.identity.component_id for component in self.machine_system.components}
                    if (
                        set(control_component_stage.component_contexts) != expected_ids
                        or set(control_component_stage.component_evaluations) != expected_ids
                    ):
                        raise ValueError("Control-only stage does not cover the exact registered component identities.")
                    if any(
                        dict(context.terminal_voltages_pu) != voltages
                        for context in control_component_stage.component_contexts.values()
                    ):
                        raise ValueError("Control-only stage was not evaluated from the exact accepted Bus-voltage solution.")
                    if algebraic_solution.topology_revision is None:
                        raise ValueError("Control-only stage requires an algebraic solution with an exact topology revision.")
                    if control_component_stage.topology_revision != algebraic_solution.topology_revision:
                        raise ValueError("Control-only stage topology revision differs from the algebraic solution.")
                    component_contexts = control_component_stage.component_contexts
                    component_evaluations = control_component_stage.component_evaluations
                except Exception as exc:
                    raise DAEAlgebraicError(
                        f"Control-only component stage evaluation failed at t={time:.12g} s: {exc}"
                    ) from exc
            else:
                component_contexts = None
                component_evaluations = None
        voltages = dict(algebraic_solution.bus_voltages)

        try:
            derivatives = (
                self.machine_system.derivatives(
                    state=state,
                    terminal_voltages=voltages,
                    mechanical_powers=self.mechanical_powers,
                    machine_connection_states=self._machine_connection_states(),
                    component_contexts=component_contexts,
                    component_evaluations=component_evaluations,
                    component_stage_evaluation=component_stage,
                    component_control_stage_evaluation=control_component_stage,
                    time=time,
                )
            )

        except Exception as exc:
            raise DAENumericalError(
                "Dynamic derivative evaluation "
                f"failed at t={time:.12g} s."
            ) from exc

        derivatives = np.asarray(
            derivatives,
            dtype=float,
        )

        if derivatives.shape != state.shape:
            raise DAENumericalError(
                "Dynamic derivative shape does "
                "not match the dynamic state."
            )

        if not np.all(
            np.isfinite(derivatives)
        ):
            raise DAENumericalError(
                "Dynamic derivative contains "
                "non-finite values."
            )

        self._last_component_stage_evaluation = component_stage or control_component_stage
        return algebraic_solution, derivatives

    def _component_stage_contexts(self, state: np.ndarray, time: float, voltages: Mapping[str, complex]) -> Mapping[str, DynamicStageContext] | None:
        if not self.machine_system.component_count:
            return None
        if self.component_context_provider is None:
            raise DAEConfigurationError("component_context_provider is required for heterogeneous DAE evaluation.")
        contexts = {}
        for component in self.machine_system.components:
            component_id = component.identity.component_id
            context = self.component_context_provider(component_id, state.copy(), time, dict(voltages))
            if not isinstance(context, DynamicStageContext):
                raise DAEConfigurationError(f"Component {component_id} context provider returned an invalid context.")
            if not np.isclose(context.simulation_time, time, rtol=0.0, atol=1e-12):
                raise DAEConfigurationError(f"Component {component_id} context time does not match DAE stage time.")
            if dict(context.terminal_voltages_pu) != dict(voltages):
                raise DAEConfigurationError(f"Component {component_id} context voltages do not match accepted algebraic stage solution.")
            contexts[component_id] = context
        return contexts

    def _machine_connection_states(self) -> dict[str, bool] | None:
        if self.machine_connection_state is None:
            return None
        return {
            machine.machine_id: bool(self.machine_connection_state(machine.machine_id))
            for machine in self.machine_system.machines
        }

    def is_machine_connected(self, machine_id: str) -> bool:
        if self.machine_connection_state is None:
            return True
        return bool(self.machine_connection_state(str(machine_id)))

    # ==================================================================
    # COMPLETE DAE EVALUATION
    # ==================================================================

    def evaluate(
        self,
        state: np.ndarray,
        time: float,
    ) -> DAESolution:
        """
        Evaluate both algebraic and differential portions of the DAE.
        """

        state = (
            self.machine_system.validate_global_state(
                state
            )
        )

        time = self._validate_time(time)

        algebraic_solution, derivatives = self._evaluate_stage(state, time)
        voltages = dict(algebraic_solution.bus_voltages)

        derivatives = np.asarray(
            derivatives,
            dtype=float,
        )

        if derivatives.shape != state.shape:
            raise DAENumericalError(
                "Derivative/state dimension "
                "mismatch."
            )

        if not np.all(
            np.isfinite(derivatives)
        ):
            raise DAENumericalError(
                "Derivative vector contains "
                "non-finite values."
            )

        return DAESolution(
            state=state,
            terminal_voltages=voltages,
            derivatives=derivatives,
            time=time,
            algebraic_quality=algebraic_solution,
        )

    # ==================================================================
    # ONE INTEGRATION STEP
    # ==================================================================

    def step(
        self,
        state: np.ndarray,
        time: float,
        dt: float,
    ) -> DAESolution:
        """
        Advance the complete DAE system by one integration step.

        The Integrator contract is:

            step(
                x,
                derivative,
                t,
                dt,
                jacobian=None,
            )

        The derivative callback is:

            derivative(state, time) -> dx/dt

        The time argument is deliberately NOT captured from the
        outer scope. This is essential for RK4 and other methods that
        evaluate derivatives at intermediate times.
        """

        # Keep an immutable-by-convention caller snapshot. A supplied
        # integrator implementation must not be able to mutate the caller's
        # accepted state while attempting a step that may later be rejected.
        state = self.machine_system.validate_global_state(state).copy()
        accepted_state_snapshot = state.copy()

        time = self._validate_time(time)
        dt = self._validate_dt(dt)
        new_time = time + dt
        if not np.isfinite(new_time):
            raise DAEConfigurationError("Integration endpoint time must remain finite.")
        self._active_step_interval_s = dt
        self._active_step_start_time_s = time
        self._active_step_start_state = accepted_state_snapshot.copy()

        # --------------------------------------------------------------
        # Full derivative callback.
        #
        # The Integrator supplies both state and evaluation time.
        # --------------------------------------------------------------

        def derivative(
            intermediate_state: np.ndarray,
            intermediate_time: float,
        ) -> np.ndarray:
            return self.derivatives(
                intermediate_state,
                intermediate_time,
            )

        integrator_acceptance = {}

        def capture_integrator_acceptance(accepted_state, accepted_time):
            if "state" in integrator_acceptance:
                raise DAEConfigurationError("Integrator published more than one accepted state for a single DAE step.")
            if not np.isclose(float(accepted_time), new_time, rtol=0.0, atol=1e-12):
                raise DAEConfigurationError("Integrator accepted-step time differs from the DAE endpoint.")
            snapshot = np.asarray(accepted_state, dtype=float).copy()
            if snapshot.shape != accepted_state_snapshot.shape or not np.all(np.isfinite(snapshot)):
                raise DAEConfigurationError("Integrator accepted-step state is invalid for the DAE state layout.")
            integrator_acceptance["state"] = snapshot

        # --------------------------------------------------------------
        # Numerical integration.
        #
        # IMPORTANT:
        # Pass BOTH time and dt.
        # --------------------------------------------------------------

        try:
            new_state = self.integrator.step(
                x=accepted_state_snapshot.copy(),
                derivative=derivative,
                t=time,
                dt=dt,
                on_accepted_step=capture_integrator_acceptance,
            )
            accepted_integrator_state = integrator_acceptance.get("state")
            if accepted_integrator_state is None or not np.array_equal(new_state, accepted_integrator_state):
                raise DAEConfigurationError("Integrator return does not match its accepted-step callback snapshot.")

        except Exception as exc:
            self._active_step_interval_s = None
            self._active_step_start_time_s = None
            self._active_step_start_state = None
            raise DAENumericalError(
                "DAE integration failed "
                f"for interval "
                f"[{time:.12g}, "
                f"{time + dt:.12g}] s."
            ) from exc

        try:
            new_state = (
                self.machine_system.validate_global_state(
                    new_state
                )
            ).copy()
        except Exception:
            self._active_step_interval_s = None
            self._active_step_start_time_s = None
            self._active_step_start_state = None
            raise

        # --------------------------------------------------------------
        # Evaluate the algebraic system at the NEW state. The accepted
        # snapshot remains untouched until this complete evaluation succeeds.
        # --------------------------------------------------------------

        try:
            endpoint = self.evaluate(
                state=new_state,
                time=new_time,
            )
            # The observer is called only after the integrator has returned a
            # complete candidate state and the endpoint algebraic/DAE evaluation
            # has succeeded. Intermediate RK/Newton trial stages never commit
            # discrete controller feedback.
            if self.accepted_step_observer is not None:
                try:
                    self.accepted_step_observer(
                        endpoint, self._last_component_stage_evaluation, time, dt
                    )
                except Exception as exc:
                    raise DAENumericalError(
                        "Accepted-step observer rejected the completed DAE step; "
                        "the step must not be published as accepted."
                    ) from exc
            return endpoint
        finally:
            self._active_step_interval_s = None
            self._active_step_start_time_s = None
            self._active_step_start_state = None

    # ==================================================================
    # EXTERNAL INPUT UPDATE
    # ==================================================================

    def set_mechanical_power(
        self,
        machine_id: str,
        value: float,
    ) -> None:
        """
        Update the external mechanical-power input for one machine.

        Future governor/turbine models may use this interface.
        """

        machine_id = str(machine_id)

        machine_ids = {
            str(machine.machine_id)
            for machine
            in self.machine_system.machines
        }

        if machine_id not in machine_ids:
            raise DAEConfigurationError(
                f"Unknown machine '{machine_id}'."
            )

        try:
            numeric_value = float(value)

        except (
            TypeError,
            ValueError,
        ) as exc:
            raise DAEConfigurationError(
                "Mechanical power must be numeric."
            ) from exc

        if not np.isfinite(numeric_value):
            raise DAEConfigurationError(
                "Mechanical power must be finite."
            )

        self.mechanical_powers[
            machine_id
        ] = numeric_value

    def set_mechanical_powers(
        self,
        values: MechanicalPowerMap,
    ) -> None:
        """
        Replace all external mechanical-power inputs.
        """

        new_values = {
            str(machine_id): float(value)
            for machine_id, value
            in dict(values).items()
        }

        machine_ids = {
            str(machine.machine_id)
            for machine
            in self.machine_system.machines
        }

        missing = (
            machine_ids
            - set(new_values)
        )

        if missing:
            raise DAEConfigurationError(
                "Missing mechanical power "
                f"inputs for: {sorted(missing)}"
            )

        unknown = (
            set(new_values)
            - machine_ids
        )

        if unknown:
            raise DAEConfigurationError(
                "Unknown machine IDs in "
                f"mechanical powers: "
                f"{sorted(unknown)}"
            )

        for machine_id, value in (
            new_values.items()
        ):
            if not np.isfinite(value):
                raise DAEConfigurationError(
                    "Mechanical power must "
                    "be finite."
                )

        self.mechanical_powers = new_values

    # ==================================================================
    # CONFIGURATION VALIDATION
    # ==================================================================

    def _validate_configuration(
        self,
    ) -> None:
        """Validate the complete DAE configuration."""

        machine_ids = {
            str(machine.machine_id)
            for machine
            in self.machine_system.machines
        }

        provided_ids = {
            str(machine_id)
            for machine_id
            in self.mechanical_powers
        }

        missing = (
            machine_ids
            - provided_ids
        )

        if missing:
            raise DAEConfigurationError(
                "Missing mechanical power "
                f"inputs for: {sorted(missing)}"
            )

        unknown = (
            provided_ids
            - machine_ids
        )

        if unknown:
            raise DAEConfigurationError(
                "Unknown machine IDs in "
                f"mechanical powers: "
                f"{sorted(unknown)}"
            )

        for machine_id, value in (
            self.mechanical_powers.items()
        ):
            try:
                numeric_value = float(value)

            except (
                TypeError,
                ValueError,
            ) as exc:
                raise DAEConfigurationError(
                    "Mechanical power for "
                    f"'{machine_id}' must be "
                    "numeric."
                ) from exc

            if not np.isfinite(numeric_value):
                raise DAEConfigurationError(
                    "Mechanical power for "
                    f"'{machine_id}' must be "
                    "finite."
                )

            self.mechanical_powers[
                str(machine_id)
            ] = numeric_value

    # ==================================================================
    # REQUIRED BUS VALIDATION
    # ==================================================================

    def _validate_required_buses(
        self,
        voltages: Mapping[str, complex],
    ) -> None:
        """
        Validate that every dynamic machine's bus has an algebraic
        voltage solution.
        """

        required_buses = {
            str(machine.bus_id)
            for machine
            in self.machine_system.machines
        }

        missing = (
            required_buses
            - set(voltages)
        )

        if missing:
            raise DAEAlgebraicError(
                "Network solver did not return "
                f"required machine-bus voltages: "
                f"{sorted(missing)}"
            )

    # ==================================================================
    # VALIDATION HELPERS
    # ==================================================================

    @staticmethod
    def _validate_time(
        value: float,
    ) -> float:
        """Validate simulation time."""

        try:
            value = float(value)

        except (
            TypeError,
            ValueError,
        ) as exc:
            raise DAEConfigurationError(
                "time must be numeric."
            ) from exc

        if not np.isfinite(value):
            raise DAEConfigurationError(
                "time must be finite."
            )

        return value

    @staticmethod
    def _validate_dt(
        value: float,
    ) -> float:
        """Validate a positive integration interval."""

        try:
            value = float(value)

        except (
            TypeError,
            ValueError,
        ) as exc:
            raise DAEConfigurationError(
                "dt must be numeric."
            ) from exc

        if not np.isfinite(value):
            raise DAEConfigurationError(
                "dt must be finite."
            )

        if value <= 0.0:
            raise DAEConfigurationError(
                "dt must be greater than zero."
            )

        return value


__all__ = [
    "AlgebraicNetworkSolution",
    "NetworkSolver",
    "ComponentInjectionProvider",
    "ComponentControlStageProvider",
    "MechanicalPowerMap",
    "DAESolverError",
    "DAEConfigurationError",
    "DAEAlgebraicError",
    "DAENumericalError",
    "DAESolution",
    "DAESolver",
]
