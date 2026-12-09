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
from plugins.motor_dynamics.solver_provider import (
    MOTOR_SOLVER_BACKENDS,
    MOTOR_SOLVER_PROVIDER_ID,
    register_motor_solver_provider,
)


class FakeMotorSolver:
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
            (ElectricalExchange(self.instance_id, "motor-current", {"rms_a": 42.0}),),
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


def test_motor_provider_registers_independent_cpu_solver_instances():
    application = FakeApplication()
    created = []

    def factory(backend):
        solver = FakeMotorSolver(backend)
        created.append(solver)
        return solver

    unregister = register_motor_solver_provider(application, solver_factory=factory)
    descriptor = application.solver_provider_registry.descriptor(MOTOR_SOLVER_PROVIDER_ID)

    assert descriptor.plugin_id == "gridforge.plugin.motor_dynamics"
    assert descriptor.supported_backends == (SolverBackend.CPU,)
    assert MOTOR_SOLVER_BACKENDS == frozenset({SolverBackend.CPU})

    for instance_id in ("motor-1", "motor-2"):
        application.multi_plugin_solver_orchestrator.add_solver(
            instance_id=instance_id,
            provider_id=MOTOR_SOLVER_PROVIDER_ID,
            backend=SolverBackend.CPU,
        )

    assert created[0] is not created[1]
    frame = application.multi_plugin_solver_orchestrator.advance_to(0.02)
    assert frame.time == 0.02
    assert {item.source_instance_id for item in frame.exchanges} == {"motor-1", "motor-2"}
    application.multi_plugin_solver_orchestrator.remove_solver("motor-1")
    application.multi_plugin_solver_orchestrator.remove_solver("motor-2")
    unregister()


def test_motor_provider_teardown_waits_for_active_motor_instances():
    application = FakeApplication()
    unregister = register_motor_solver_provider(
        application,
        solver_factory=lambda backend: FakeMotorSolver(backend),
    )
    application.multi_plugin_solver_orchestrator.add_solver(
        instance_id="motor-1",
        provider_id=MOTOR_SOLVER_PROVIDER_ID,
        backend=SolverBackend.CPU,
    )

    with pytest.raises(SolverProviderRegistrationError, match="active"):
        unregister()

    application.multi_plugin_solver_orchestrator.remove_solver("motor-1")
    unregister()

    with pytest.raises(SolverProviderRegistrationError, match="Unknown solver provider"):
        application.solver_provider_registry.descriptor(MOTOR_SOLVER_PROVIDER_ID)


def test_motor_provider_rejects_gpu_and_npu_until_batch_contract_exists():
    application = FakeApplication()
    register_motor_solver_provider(
        application,
        solver_factory=lambda backend: FakeMotorSolver(backend),
    )

    with pytest.raises(SolverProviderRegistrationError, match="does not support backend"):
        application.multi_plugin_solver_orchestrator.add_solver(
            instance_id="motor-gpu",
            provider_id=MOTOR_SOLVER_PROVIDER_ID,
            backend=SolverBackend.GPU,
        )

    with pytest.raises(SolverProviderRegistrationError, match="does not support backend"):
        application.multi_plugin_solver_orchestrator.add_solver(
            instance_id="motor-npu",
            provider_id=MOTOR_SOLVER_PROVIDER_ID,
            backend=SolverBackend.NPU,
        )


def test_motor_provider_rejects_duplicate_registration():
    application = FakeApplication()
    factory = lambda backend: FakeMotorSolver(backend)
    register_motor_solver_provider(application, solver_factory=factory)

    with pytest.raises(SolverProviderRegistrationError, match="already registered"):
        register_motor_solver_provider(application, solver_factory=factory)
