import numpy as np
import pytest

from core.solver.dynamics import (
    DAESolver, DynamicComponentEvaluation, DynamicComponentIdentity,
    DynamicInitializationResult, DynamicStageContext, DynamicStateDescriptor,
    Integrator, MultiMachineSystem,
)
from core.solver.dynamics.machine_models import ClassicalSynchronousMachine
from core.solver.dynamics.multimachine import MultiMachineError, StateLayoutError


class FourStateComponent:
    def __init__(self):
        self._identity = DynamicComponentIdentity("G2", "tests.four_state", "1")
        self._descriptors = tuple(
            DynamicStateDescriptor(f"x{i}", "pu", 1.0, float(i+1), "test fixture")
            for i in range(4)
        )
    @property
    def identity(self): return self._identity
    @property
    def state_descriptors(self): return self._descriptors
    def initialize(self, context):
        return DynamicInitializationResult((1.0,2.0,3.0,4.0),0.0,1e-9,True,{"fixture":"verified"})
    def evaluate(self, context, state):
        return DynamicComponentEvaluation(tuple(float(v)+context.simulation_time for v in state),())


def _context(time=0.0, voltages=None):
    return DynamicStageContext(time, voltages or {"B2":1+0j}, {"drive":0.0}, 7, {"source":"test"})


def test_mixed_classical_and_component_states_pack_in_deterministic_order():
    system=MultiMachineSystem((ClassicalSynchronousMachine("G1","B1",H=3.0,Xd_prime=0.3),),components=(FourStateComponent(),))
    component_states=system.initialize_components({"G2":_context()})
    state=system.pack_states({"G1":np.array([0.1,0.2])},component_states=component_states)
    assert system.state_size==6 and system.machine_count==1 and system.component_count==1
    np.testing.assert_allclose(state,[0.1,0.2,1,2,3,4])
    assert system.unpack_component_states(state)["G2"]==(1.0,2.0,3.0,4.0)


def test_component_initialization_and_state_registration_fail_closed():
    system=MultiMachineSystem((ClassicalSynchronousMachine("G1","B1",H=3.0,Xd_prime=0.3),),components=(FourStateComponent(),))
    with pytest.raises(StateLayoutError,match="contexts must match exactly"):
        system.initialize_components({})
    with pytest.raises(StateLayoutError,match="explicit equilibrium-validated"):
        system.pack_states({"G1":np.array([0.0,0.0])})


def test_component_derivatives_are_assembled_after_classical_state_slice():
    system=MultiMachineSystem((ClassicalSynchronousMachine("G1","B1",H=3.0,Xd_prime=0.3),),components=(FourStateComponent(),))
    state=system.pack_states({"G1":np.array([0.0,0.0])},component_states={"G2":(1,2,3,4)})
    derivative=system.derivatives(state,{"B1":1+0j},{"G1":0.0},component_contexts={"G2":_context(0.25)})
    assert derivative.shape==(6,)
    np.testing.assert_allclose(derivative[2:],[1.25,2.25,3.25,4.25])
    with pytest.raises(MultiMachineError,match="stage contexts must match exactly"):
        system.derivatives(state,{"B1":1+0j},{"G1":0.0})


def test_dae_re_solves_network_and_component_context_at_all_rk4_stages():
    system=MultiMachineSystem((ClassicalSynchronousMachine("G1","B1",H=3.0,Xd_prime=0.3),),components=(FourStateComponent(),))
    state=system.pack_states({"G1":np.array([0.0,0.0])},component_states={"G2":(1,2,3,4)})
    network_samples=[]; context_samples=[]
    def network_solver(x,t):
        network_samples.append((np.asarray(x).copy(),float(t)))
        return {"B1":1+0j,"B2":1+0j}
    def context_provider(component_id,x,t,voltages):
        context_samples.append((component_id,np.asarray(x).copy(),float(t)))
        return _context(t,voltages)
    dae=DAESolver(system,network_solver,{"G1":0.0},integrator=Integrator("RK4"),component_context_provider=context_provider)
    solution=dae.step(state,time=0.0,dt=0.1)
    assert solution.time==pytest.approx(0.1)
    assert len(network_samples)==5 and len(context_samples)==5
    expected=[0.0,0.05,0.05,0.1,0.1]
    np.testing.assert_allclose([x[1] for x in network_samples],expected,rtol=0.0,atol=1e-12)
    np.testing.assert_allclose([x[2] for x in context_samples],expected,rtol=0.0,atol=1e-12)
    np.testing.assert_array_equal(state,[0,0,1,2,3,4])


def test_dae_requires_context_provider_for_registered_components():
    system=MultiMachineSystem((ClassicalSynchronousMachine("G1","B1",H=3.0,Xd_prime=0.3),),components=(FourStateComponent(),))
    with pytest.raises(Exception,match="component_context_provider"):
        DAESolver(system,lambda x,t:{"B1":1+0j},{"G1":0.0},integrator=Integrator("RK4"))
