"""
GridForge Dynamic Solver
========================

Public package exports for the current dynamic solver implementation.

Author: Subhendu Mishra
"""

from .integrator import Integrator, RK4Integrator, TrapezoidalIntegrator
from .swing_equation import SwingEquation
from .machine_models import (
    ClassicalMachineParameters,
    ClassicalSynchronousMachine,
    MachineElectricalOutput,
)
from .multimachine import MultiMachineSystem
from .dynamic_component_factory import (
    DynamicComponentFactoryError,
    UnknownDynamicComponentModelError,
    DynamicComponentModelFactory,
    DynamicComponentModelFactoryRegistry,
)
from .classical_adapter import ClassicalMachineContractAdapter, ClassicalSynchronousMachineFactory
from .component_state_layout import DynamicComponentStateSlice, DynamicComponentStateLayout
from .component_contract import (
    DYNAMIC_COMPONENT_CONTRACT_VERSION,
    DynamicComponentContractError,
    DynamicComponentIdentity,
    DynamicStateDescriptor,
    DynamicStageContext,
    DynamicTerminalIdentity,
    DynamicTerminalOutput,
    DynamicMechanicalPowerOutput,
    DynamicCurrentBaseConversion,
    DynamicConductorCurrentInjection,
    DynamicPositiveSequenceCurrentInjection,
    DynamicAlgebraicInjectionNode,
    DynamicAlgebraicInjectionInput,
    DynamicComponentStageEvaluation,
    DynamicControlComponentStageEvaluation,
    DynamicAlgebraicInjectionResult,
    build_dynamic_algebraic_injection_input,
    reduce_abc_conductor_injections_to_positive_sequence,
    map_positive_sequence_current_to_conductors,
    convert_dynamic_terminal_current_to_system_pu,
    DynamicComponentTerminalBinding,
    DynamicComponentConductorBinding,
    DynamicComponentEvaluation,
    DynamicInitializationResult,
    DynamicComponent,
    validate_component_evaluation,
    validate_component_conductor_bindings,
    resolve_component_terminal_outputs,
    validate_initialization,
)
from .events import EventBatchConflictError, EventExecution, EventManager, EventOperation, EventTransition, SimulationEvent
from .dae_solver import (
    AlgebraicNetworkSolution,
    NetworkSolver,
    MechanicalPowerMap,
    DAESolverError,
    DAEConfigurationError,
    DAEAlgebraicError,
    DAENumericalError,
    DAESolution,
    DAESolver,
)
from .transient_stability import (
    MachineFrequencyReadModel,
    TransientStabilityError,
    TransientStabilityResult,
    TransientStabilitySolver,
)

__all__ = [
    "Integrator",
    "RK4Integrator",
    "TrapezoidalIntegrator",
    "SwingEquation",
    "ClassicalMachineParameters",
    "ClassicalSynchronousMachine",
    "MachineElectricalOutput",
    "MultiMachineSystem",
    "DynamicComponentFactoryError",
    "UnknownDynamicComponentModelError",
    "DynamicComponentModelFactory",
    "DynamicComponentModelFactoryRegistry",
    "ClassicalMachineContractAdapter",
    "ClassicalSynchronousMachineFactory",
    "DynamicComponentStateSlice",
    "DynamicComponentStateLayout",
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
    "map_positive_sequence_current_to_conductors",
    "convert_dynamic_terminal_current_to_system_pu",
    "DynamicComponentTerminalBinding",
    "DynamicComponentConductorBinding",
    "DynamicComponentEvaluation",
    "DynamicInitializationResult",
    "DynamicComponent",
    "validate_component_evaluation",
    "validate_component_conductor_bindings",
    "resolve_component_terminal_outputs",
    "validate_initialization",
    "SimulationEvent",
    "EventOperation",
    "EventBatchConflictError",
    "EventExecution",
    "EventTransition",
    "EventManager",
    "AlgebraicNetworkSolution",
    "NetworkSolver",
    "MechanicalPowerMap",
    "DAESolverError",
    "DAEConfigurationError",
    "DAEAlgebraicError",
    "DAENumericalError",
    "DAESolution",
    "DAESolver",
    "MachineFrequencyReadModel",
    "TransientStabilityError",
    "TransientStabilityResult",
    "TransientDiscontinuity",
    "TransientStabilitySolver",
]
