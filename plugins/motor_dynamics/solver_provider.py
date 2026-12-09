"""Application registration bridge for the independent motor solver plugin.

The motor plugin retains its own numerical implementation. This bridge only
registers a plugin-owned SolverPlugin factory with the Application contract.
The current per-instance provider is CPU-only: the existing CUDA implementation
is batch-oriented and cannot truthfully be exposed as one independent solver
instance per motor. NPU remains inference-only.
"""
from __future__ import annotations

from typing import Callable

from core.application.solver_provider import (
    SOLVER_PROVIDER_CONTRACT_VERSION,
    MultiPluginSolverOrchestrator,
    SolverBackend,
    SolverPlugin,
    SolverProviderDescriptor,
    SolverProviderRegistry,
)

MOTOR_SOLVER_PROVIDER_ID = "gridforge.plugin.motor_dynamics.solver"
MOTOR_PLUGIN_ID = "gridforge.plugin.motor_dynamics"
MOTOR_SOLVER_PROVIDER_VERSION = "2.0.0"
MOTOR_SOLVER_BACKENDS = frozenset({SolverBackend.CPU})

MotorSolverFactory = Callable[[SolverBackend], SolverPlugin]


def register_motor_solver_provider(
    application: object,
    *,
    solver_factory: MotorSolverFactory,
) -> Callable[[], None]:
    """Register one independent motor solver provider with Application.

    The supplied factory must return a fresh plugin-owned SolverPlugin for
    each motor instance. The existing CUDA batch solver is intentionally not
    advertised here because the orchestrator advances independent instances
    individually; GPU support needs a batch-aware orchestration contract.
    """
    if not callable(solver_factory):
        raise TypeError("solver_factory must be callable")

    registry = getattr(application, "solver_provider_registry", None)
    orchestrator = getattr(application, "multi_plugin_solver_orchestrator", None)
    if not isinstance(registry, SolverProviderRegistry):
        raise TypeError("application must expose its SolverProviderRegistry")
    if not isinstance(orchestrator, MultiPluginSolverOrchestrator):
        raise TypeError("application must expose its MultiPluginSolverOrchestrator")

    descriptor = SolverProviderDescriptor(
        provider_id=MOTOR_SOLVER_PROVIDER_ID,
        plugin_id=MOTOR_PLUGIN_ID,
        provider_version=MOTOR_SOLVER_PROVIDER_VERSION,
        contract_version=SOLVER_PROVIDER_CONTRACT_VERSION,
        supported_backends=(SolverBackend.CPU,),
        workloads=frozenset({"ode"}),
        precisions=frozenset({"float64"}),
        coupling_modes=frozenset({"partitioned"}),
    )

    def create_solver(backend: SolverBackend) -> SolverPlugin:
        if backend is not SolverBackend.CPU:
            raise ValueError("motor per-instance provider currently supports CPU only")
        return solver_factory(backend)

    registry.register(descriptor, create_solver)

    def unregister() -> None:
        orchestrator.unregister_provider(
            MOTOR_SOLVER_PROVIDER_ID,
            expected_factory=create_solver,
        )

    return unregister


__all__ = [
    "MOTOR_SOLVER_PROVIDER_ID",
    "MOTOR_PLUGIN_ID",
    "MOTOR_SOLVER_PROVIDER_VERSION",
    "MOTOR_SOLVER_BACKENDS",
    "register_motor_solver_provider",
]
