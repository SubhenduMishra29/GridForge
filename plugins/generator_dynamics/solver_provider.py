"""Application registration bridge for the independent generator solver plugin.

The generator plugin supplies its own solver factory and numerical method.
This module only publishes that implementation through the stable
Application-owned provider contract; it imports no accelerator runtime and
does not place generator physics in Core.
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Callable

from .incremental_solver import create_generator_incremental_solver\n\nfrom core.application.solver_provider import (
    SOLVER_PROVIDER_CONTRACT_VERSION,
    MultiPluginSolverOrchestrator,
    SolverBackend,
    SolverPlugin,
    SolverProviderDescriptor,
    SolverProviderRegistry,
)

GENERATOR_SOLVER_PROVIDER_ID = "gridforge.plugin.generator_dynamics.solver"
GENERATOR_PLUGIN_ID = "gridforge.plugin.generator_dynamics"
GENERATOR_SOLVER_PROVIDER_VERSION = "0.1.0"
GENERATOR_SOLVER_BACKENDS = frozenset({SolverBackend.CPU})

GeneratorSolverFactory = Callable[[SolverBackend], SolverPlugin]


def register_generator_solver_provider(
    application: object,
    *,
    solver_factory: GeneratorSolverFactory,
    supported_backends: Iterable[SolverBackend] = (SolverBackend.CPU,),
) -> Callable[[], None]:
    """Register the generator's independent solver with Application.

    solver_factory must construct a fresh plugin-owned implementation of
    SolverPlugin for every backend request. The registry and orchestrator
    validate the contract and reject shared active solver objects.

    NPU inference remains a separate generator workload policy; this provider
    represents authoritative physical transient simulation, for which the
    current generator compute policy permits CPU/GPU only.
    """
    if not callable(solver_factory):
        raise TypeError("solver_factory must be callable")

    registry = getattr(application, "solver_provider_registry", None)
    orchestrator = getattr(application, "multi_plugin_solver_orchestrator", None)
    if not isinstance(registry, SolverProviderRegistry):
        raise TypeError("application must expose its SolverProviderRegistry")
    if not isinstance(orchestrator, MultiPluginSolverOrchestrator):
        raise TypeError("application must expose its MultiPluginSolverOrchestrator")

    try:
        backends = tuple(SolverBackend(item) for item in supported_backends)
    except (TypeError, ValueError) as exc:
        raise ValueError("supported_backends must contain valid SolverBackend values") from exc
    if not backends or len(backends) != len(set(backends)):
        raise ValueError("supported_backends must be non-empty and contain no duplicates")
    unsupported = set(backends) - GENERATOR_SOLVER_BACKENDS
    if unsupported:
        names = ", ".join(sorted(item.value for item in unsupported))
        raise ValueError(
            f"generator physical solver cannot register unsupported backend(s): {names}; "
            "NPU remains inference-only"
        )

    descriptor = SolverProviderDescriptor(
        provider_id=GENERATOR_SOLVER_PROVIDER_ID,
        plugin_id=GENERATOR_PLUGIN_ID,
        provider_version=GENERATOR_SOLVER_PROVIDER_VERSION,
        contract_version=SOLVER_PROVIDER_CONTRACT_VERSION,
        supported_backends=backends,
        workloads=frozenset({"dae"}),
        precisions=frozenset({"float64"}),
        coupling_modes=frozenset({"partitioned", "co_simulation"}),
    )

    def create_solver(backend: SolverBackend) -> SolverPlugin:
        # The registry performs canonical method-contract validation. This
        # bridge deliberately does not wrap or replace plugin solver state.
        return solver_factory(backend)

    registry.register(descriptor, create_solver)

    def unregister() -> None:
        """Release registration only after every generator solver has stopped."""
        orchestrator.unregister_provider(
            GENERATOR_SOLVER_PROVIDER_ID,
            expected_factory=create_solver,
        )

    return unregister


__all__ = [
    "GENERATOR_SOLVER_PROVIDER_ID",
    "GENERATOR_PLUGIN_ID",
    "GENERATOR_SOLVER_PROVIDER_VERSION",
    "GENERATOR_SOLVER_BACKENDS",
    "register_generator_solver_provider",
]
