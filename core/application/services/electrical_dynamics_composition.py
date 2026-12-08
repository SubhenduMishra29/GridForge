"""Shared Application-owned capability surface for electrical dynamics plugins.

This object exposes only host capabilities that exist today. It does not
manufacture generator/load solvers or claim fully coupled transient execution.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .motor_dynamics_service import MotorDynamicsComposition


@dataclass(frozen=True, slots=True)
class ElectricalDynamicsCapability:
    """Truthful host capability state; registration never implies execution."""

    model_registered: bool
    solver_adapter_available: bool
    executable_study: bool
    fully_coupled_network_execution: bool
    measurement_point_normalization_available: bool
    measurement_channel_access_available: bool
    core_terminal_injection_contract_available: bool
    network_coupling_protocol_available: bool




class ElectricalDynamicsApplicationComposition(MotorDynamicsComposition):
    """Single Application-owned host composition shared by dynamics plugins.

    This first integration slice exposes only capabilities backed by current
    Application services. Generator/load execution and coupled transient
    execution remain unavailable until their host solvers and study loop exist.
    """

    def __init__(self, application: Any) -> None:
        super().__init__(application)
        from core.application.electrical_dynamics_read_models import MotorSimulationReadModelStore

        self.motor_read_models = MotorSimulationReadModelStore()
        self.generator_transient_solver = None
        self.generator_augmented_transient_solver = None
        self.load_transient_solver = None
        from core.application.events import ProjectClosed, ProjectLoaded

        self._project_events = (ProjectLoaded, ProjectClosed)
        self._project_event_callback = self._on_project_transition
        self._closed = False
        for event_type in self._project_events:
            application.event_bus.subscribe(event_type, self._project_event_callback)

    def _on_project_transition(self, _event: Any) -> None:
        """Invalidate project-scoped projections only after a committed transition."""
        if not self._closed:
            self.motor_read_models.clear()

    def close(self) -> None:
        """Release Application-owned lifecycle subscriptions at Application shutdown."""
        if self._closed:
            return
        errors: list[BaseException] = []
        for event_type in reversed(self._project_events):
            try:
                self.application.event_bus.unsubscribe(
                    event_type, self._project_event_callback
                )
            except BaseException as exc:
                errors.append(exc)
        if errors:
            raise RuntimeError(
                "Electrical dynamics composition shutdown incomplete: "
                + "; ".join(f"{type(error).__name__}: {error}" for error in errors)
            ) from errors[0]
        self.motor_read_models.clear()
        self._closed = True

    @property
    def dynamic_component_contracts(self) -> Mapping[str, Any]:
        """Expose Core-owned dynamic contracts without creating plugin copies."""
        from types import MappingProxyType
        from core.solver.dynamics import (
            DynamicComponentBinding,
            DynamicComponentEvaluation,
            DynamicComponentInputs,
            DynamicStateComponent,
            DynamicTerminalInjection,
            aggregate_dynamic_terminal_injections,
        )

        return MappingProxyType({
            "component_binding": DynamicComponentBinding,
            "component_evaluation": DynamicComponentEvaluation,
            "component_inputs": DynamicComponentInputs,
            "state_component": DynamicStateComponent,
            "terminal_injection": DynamicTerminalInjection,
            "aggregate_terminal_injections": aggregate_dynamic_terminal_injections,
        })

    @property
    def network_coupling_contract(self) -> Any:
        """Expose the Core stage-solver protocol, not a fabricated solver adapter."""
        from core.solver.dynamics import DynamicNetworkSolver
        return DynamicNetworkSolver

    @property
    def measurement_channels(self) -> tuple[Any, ...]:
        """Read the active canonical Application measurement-channel snapshot."""
        return tuple(self.application.measurement_channel_service.channels)

    @property
    def capability_report(self) -> Mapping[str, ElectricalDynamicsCapability]:
        """Report host capabilities without equating catalogue registration to execution."""
        from types import MappingProxyType

        def report(*, registered: bool, solver: bool, study: bool) -> ElectricalDynamicsCapability:
            return ElectricalDynamicsCapability(
                model_registered=registered,
                solver_adapter_available=solver,
                executable_study=study,
                fully_coupled_network_execution=False,
                measurement_point_normalization_available=False,
                measurement_channel_access_available=True,
                core_terminal_injection_contract_available=True,
                network_coupling_protocol_available=True,
            )

        return MappingProxyType({
            "generator": report(registered=False, solver=False, study=False),
            "motor": report(registered=True, solver=True, study=True),
            "load": report(registered=False, solver=False, study=False),
        })



__all__ = ["ElectricalDynamicsCapability", "ElectricalDynamicsApplicationComposition"]
