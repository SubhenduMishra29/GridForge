"""Shared interoperability contracts for GridForge electrical-dynamics plugins.

This package defines plugin-facing equipment and measurement contracts only.
It does not instantiate an Application service, register plugins, schedule
studies, or connect a dynamics component to the production DAE solver.
"""
from .composition import (
    ElectricalDynamicsComposition,
    require_electrical_dynamics_composition,
)
from .contracts import (
    DynamicsEquipmentBinding,
    DynamicsEquipmentKind,
    DynamicsModelCapability,
    DynamicsModelReadiness,
    DynamicsParticipant,
    MeasurementPointContract,
    equipment_binding_from_endpoint,
    normalize_measurement_points,
    participant_from_endpoint,
    validate_unique_equipment_participants,
)

__all__ = [
    "ElectricalDynamicsComposition",
    "require_electrical_dynamics_composition",
    "DynamicsEquipmentBinding",
    "DynamicsEquipmentKind",
    "DynamicsModelCapability",
    "DynamicsModelReadiness",
    "DynamicsParticipant",
    "MeasurementPointContract",
    "equipment_binding_from_endpoint",
    "normalize_measurement_points",
    "participant_from_endpoint",
    "validate_unique_equipment_participants",
]
