from __future__ import annotations

import pytest

from core.application.solver_provider import (
    ElectricalExchange,
    MultiPluginSolverOrchestrator,
    SolverAdvanceResult,
    SolverBackend,
    SolverProviderRegistry,
    SolverProviderRegistrationError,
)
from plugins.generator_dynamics.solver_provider import (
    GENERATOR_SOLVER_PROVIDER_ID,
    register_generator_solver_provider,
)


class FakeGeneratorSolver:
    def __init__(self, backend: SolverBackend) -> None:
        self.backend = backend
        self.time = 0.0
        self.steps = 0

    def initialize(self, *, instance_id, initial_time, configuration):
        self.instance_id = instance_id
        self.time = initial_time

    def advance_to(self, *, target_time, exchanges):
        self.time = target_time
        self.steps += 1
        return SolverAdvanceResult(
            target_time,
            (ElectricalExchange(self.instance_id, "generator-p", {"p_pu": 0.8}),),
        )

    def checkpoint(self):
        return self.time, self.steps

    def restore(self, checkpoint):
        self.time, self.steps = checkpoint


class FakeApplication:
    def __init__(self) -> None:
        self.solver_provider_registry = SolverProviderRegistry()
        self.multi_plugin_solver_orchestrator = MultiPluginSolverOrchestrator(
            self.solver_provider_registry
        )


def test_generator_provider_registers_independent_cpu_gpu_solver_instances():
    application = FakeApplication()
    created = []

    def factory(backend):
        solver = FakeGeneratorSolver(backend)
        created.append(solver)
        return solver

    unregister = register_generator_solver_provider(
        application,
        solver_factory=factory,
        supported_backends=(SolverBackend.CPU, SolverBackend.GPU),
    )
    descriptor = application.solver_provider_registry.descriptor(
        GENERATOR_SOLVER_PROVIDER_ID
    )

    assert descriptor.plugin_id == "gridforge.plugin.generator_dynamics"
    assert descriptor.supported_backends == (SolverBackend.CPU, SolverBackend.GPU)

    application.multi_plugin_solver_orchestrator.add_solver(
        instance_id="generator-cpu",
        provider_id=GENERATOR_SOLVER_PROVIDER_ID,
        backend=SolverBackend.CPU,
    )
    application.multi_plugin_solver_orchestrator.add_solver(
        instance_id="generator-gpu",
        provider_id=GENERATOR_SOLVER_PROVIDER_ID,
        backend=SolverBackend.GPU,
    )
    assert created[0] is not created[1]
    frame = application.multi_plugin_solver_orchestrator.advance_to(0.01)
    assert frame.time == 0.01
    assert {item.source_instance_id for item in frame.exchanges} == {
        "generator-cpu",
        "generator-gpu",
    }


def test_generator_provider_teardown_is_blocked_until_instances_are_removed():
    application = FakeApplication()
    unregister = register_generator_solver_provider(
        application,
        solver_factory=lambda backend: FakeGeneratorSolver(backend),
    )
    application.multi_plugin_solver_orchestrator.add_solver(
        instance_id="generator-1",
        provider_id=GENERATOR_SOLVER_PROVIDER_ID,
        backend=SolverBackend.CPU,
    )

    with pytest.raises(SolverProviderRegistrationError, match="active"):
        unregister()

    application.multi_plugin_solver_orchestrator.remove_solver("generator-1")
    unregister()

    with pytest.raises(SolverProviderRegistrationError, match="Unknown solver provider"):
        application.solver_provider_registry.descriptor(GENERATOR_SOLVER_PROVIDER_ID)


def test_generator_physical_solver_does_not_register_npu_inference_backend():
    application = FakeApplication()

    with pytest.raises(ValueError, match="NPU remains inference-only"):
        register_generator_solver_provider(
            application,
            solver_factory=lambda backend: FakeGeneratorSolver(backend),
            supported_backends=(SolverBackend.CPU, SolverBackend.NPU),
        )


def test_generator_provider_rejects_duplicate_registration():
    application = FakeApplication()
    factory = lambda backend: FakeGeneratorSolver(backend)
    register_generator_solver_provider(application, solver_factory=factory)

    with pytest.raises(SolverProviderRegistrationError, match="already registered"):
        register_generator_solver_provider(application, solver_factory=factory)
