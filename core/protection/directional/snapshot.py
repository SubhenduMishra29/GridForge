"""Opaque, immutable ANSI 67 measurement-cycle snapshot contract.

Only the active ProtectionRuntime issuance path creates accepted instances.
The issuer capability is carried by the snapshot and checked against the
capability attached to the Application-created ProtectionContext.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

_DIRECTIONAL_SNAPSHOT_SEAL = object()

@dataclass(frozen=True, slots=True)
class _AuthoritativeDirectionalSnapshot:
    _seal: object
    _issuer: object
    element_id: str
    voltage_value: complex
    current_value: complex
    voltage_phase_pair: str
    current_phase: str
    characteristic: str
    forward_angle_deg: float
    operating_tolerance_deg: float
    voltage_angle: float
    current_angle: float
    voltage_channel_id: str
    current_channel_id: str
    voltage_channel_identity: int
    current_channel_identity: int
    sample_timestamp: float
    sample_timestamp_domain: str
    acquisition_frame_id: str
    voltage_reference_basis_id: str
    current_reference_basis_id: str
    voltage_sample_sequence: Any
    current_sample_sequence: Any
    project_id: str
    activation_generation: int
    configuration_identity: int
    runtime_identity: int

__all__ = []
