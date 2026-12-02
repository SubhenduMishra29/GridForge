"""Study-specific Line/Cable conductor-data applicability diagnostics.

These are read-side engineering diagnostics. They do not prepare a solver,
mutate Core, infer absent parameters, or claim whole-network readiness.
"""
from __future__ import annotations

import math
from typing import Any


def _finite_nonzero_pair(first: Any, second: Any) -> bool:
    try:
        a, b = float(first), float(second)
    except (TypeError, ValueError, OverflowError):
        return False
    return math.isfinite(a) and math.isfinite(b) and not (a == 0.0 and b == 0.0)


def _diagnostic(
    study_id: str,
    status: str,
    code: str,
    severity: str,
    message: str,
    *,
    missing_data: tuple[str, ...] = (),
    boundary: str | None = None,
) -> dict[str, Any]:
    return {
        "study_id": study_id,
        "status": status,
        "code": code,
        "severity": severity,
        "message": message,
        "missing_data": missing_data,
        "boundary": boundary,
    }


def assess_line_cable_study_applicability(branch: Any) -> tuple[dict[str, Any], ...]:
    """Return deterministic, equipment-local study-data diagnostics.

    READY means only that this branch's declared data passes the checks below.
    Network topology, source/fault inventories, study bases, solver options and
    runtime support remain separate preparation requirements.
    """
    branch_type = type(branch).__name__.lower()
    if branch_type not in {"line", "cable"}:
        raise TypeError("Applicability assessment accepts only Line or Cable Core objects.")

    equipment_id = str(getattr(branch, "id", "<unknown>"))
    active = bool(getattr(branch, "in_service", True))
    system = getattr(branch, "conductor_system", None)
    findings: list[dict[str, Any]] = []

    if not active:
        for study_id in (
            "power_flow",
            "short_circuit_three_phase",
            "short_circuit_line_to_line",
            "short_circuit_unbalanced",
            "phase_domain_short_circuit",
            "conductor_thermal",
        ):
            findings.append(_diagnostic(
                study_id,
                "NOT_APPLICABLE",
                "BRANCH_OUT_OF_SERVICE",
                "INFO",
                f"{branch_type.title()} {equipment_id} is out of service and is excluded from active-network study preparation.",
            ))
        return tuple(findings)

    if branch_type == "line":
        scalar_pair = _finite_nonzero_pair(
            getattr(branch, "resistance_ohm", None),
            getattr(branch, "reactance_ohm", None),
        )
        zero_pair = (
            getattr(branch, "zero_sequence_resistance_ohm", None),
            getattr(branch, "zero_sequence_reactance_ohm", None),
        )
    else:
        scalar_pair = (
            _finite_nonzero_pair(
                getattr(branch, "r1_ohm_per_km", None),
                getattr(branch, "x1_ohm_per_km", None),
            )
            and math.isfinite(float(getattr(branch, "length_km", 0.0)))
            and float(getattr(branch, "length_km", 0.0)) > 0.0
        )
        zero_pair = (
            getattr(branch, "r0_ohm_per_km", None),
            getattr(branch, "x0_ohm_per_km", None),
        )

    if scalar_pair:
        findings.append(_diagnostic(
            "power_flow",
            "READY",
            "SCALAR_BRANCH_DATA_AVAILABLE",
            "INFO",
            f"{branch_type.title()} {equipment_id} has scalar positive-sequence branch data for the existing conventional power-flow model.",
            boundary="The conventional scalar Y-bus uses the Line/Cable scalar parameters; the physical multi-conductor matrix is retained separately and is not substituted into this scalar model.",
        ))
    else:
        findings.append(_diagnostic(
            "power_flow",
            "BLOCKED",
            "SCALAR_BRANCH_DATA_INCOMPLETE",
            "ERROR",
            f"{branch_type.title()} {equipment_id} lacks a usable scalar positive-sequence series impedance or positive physical length.",
            missing_data=("non-zero finite positive-sequence R/X", "positive finite length for Cable") if branch_type == "cable" else ("finite non-zero Line series impedance",),
        ))

    if scalar_pair:
        findings.append(_diagnostic(
            "short_circuit_three_phase",
            "READY",
            "POSITIVE_SEQUENCE_DATA_AVAILABLE",
            "INFO",
            f"{branch_type.title()} {equipment_id} has positive-sequence impedance data for three-phase sequence-network preparation.",
            boundary="Network topology, study base, source equivalents and fault definition are checked by the short-circuit preparation workflow.",
        ))
    else:
        findings.append(_diagnostic(
            "short_circuit_three_phase",
            "BLOCKED",
            "POSITIVE_SEQUENCE_DATA_MISSING",
            "ERROR",
            f"{branch_type.title()} {equipment_id} cannot provide a valid positive-sequence series impedance.",
            missing_data=("valid positive-sequence series impedance",),
        ))

    # LL faults use positive and negative sequence networks, not zero sequence.
    # The current preparation path reuses positive-sequence branch impedance
    # for negative sequence; keep that limitation explicit in the report.
    if scalar_pair:
        findings.append(_diagnostic(
            "short_circuit_line_to_line",
            "READY",
            "POSITIVE_SEQUENCE_DATA_AVAILABLE",
            "INFO",
            f"{branch_type.title()} {equipment_id} has the branch data used by the current positive/negative-sequence line-to-line preparation path.",
            boundary="The current solver uses positive-sequence branch impedance for negative sequence. Zero-sequence data is not required for an LL fault. Network topology, study base, source equivalents and fault definition remain preparation requirements.",
        ))
    else:
        findings.append(_diagnostic(
            "short_circuit_line_to_line",
            "BLOCKED",
            "POSITIVE_SEQUENCE_DATA_MISSING",
            "ERROR",
            f"{branch_type.title()} {equipment_id} cannot provide valid positive-sequence impedance for the current line-to-line sequence preparation path.",
            missing_data=("valid positive-sequence series impedance",),
        ))

    z0_available = _finite_nonzero_pair(*zero_pair)
    if z0_available:
        findings.append(_diagnostic(
            "short_circuit_unbalanced",
            "READY",
            "ZERO_SEQUENCE_DATA_EXPLICIT",
            "INFO",
            f"{branch_type.title()} {equipment_id} declares non-zero zero-sequence resistance and reactance.",
            boundary="The current sequence preparation uses the positive-sequence impedance for negative sequence; zero sequence must be explicitly declared. This diagnostic does not establish earth-return topology.",
        ))
    else:
        findings.append(_diagnostic(
            "short_circuit_unbalanced",
            "BLOCKED",
            "ZERO_SEQUENCE_DATA_MISSING",
            "ERROR",
            f"{branch_type.title()} {equipment_id} has no complete explicit non-zero zero-sequence impedance pair; unbalanced sequence-fault studies cannot use this branch.",
            missing_data=("zero-sequence resistance", "zero-sequence reactance"),
        ))

    if system is None:
        findings.append(_diagnostic(
            "phase_domain_short_circuit",
            "BLOCKED",
            "PHYSICAL_CONDUCTOR_SYSTEM_MISSING",
            "ERROR",
            f"{branch_type.title()} {equipment_id} has no explicit physical conductor inventory and phase-domain impedance matrix.",
            missing_data=("physical conductor inventory", "ordered series impedance matrix", "physical route length"),
        ))
        findings.append(_diagnostic(
            "conductor_thermal",
            "BLOCKED",
            "PHYSICAL_CONDUCTOR_SYSTEM_MISSING",
            "ERROR",
            f"{branch_type.title()} {equipment_id} has no physical conductor records to which thermal parameters can be assigned.",
            missing_data=("physical conductor inventory", "per-conductor thermal parameters"),
        ))
        return tuple(findings)

    findings.append(_diagnostic(
        "phase_domain_short_circuit",
        "EQUIPMENT_DATA_READY",
        "PHYSICAL_CONDUCTOR_MATRIX_DECLARED",
        "INFO",
        f"{branch_type.title()} {equipment_id} has an explicit physical conductor inventory and ordered series impedance matrix.",
        boundary="Whole-study readiness still requires complete active Line/Cable coverage, resolved canonical terminal topology, compatible Bus voltage bases, explicit study MVA base, supported source equivalents and explicit fault connections. Neutral/PE/screen return paths are never inferred.",
    ))

    thermal_missing = tuple(
        item.conductor_id
        for item in system.conductors
        if item.thermal_parameters is None
    )
    if thermal_missing:
        findings.append(_diagnostic(
            "conductor_thermal",
            "BLOCKED",
            "CONDUCTOR_THERMAL_PARAMETERS_MISSING",
            "WARNING",
            f"{branch_type.title()} {equipment_id} has no complete thermal parameter set for conductor(s): {', '.join(thermal_missing)}.",
            missing_data=tuple(f"{identity}: seven explicit thermal parameters" for identity in thermal_missing),
        ))
    else:
        findings.append(_diagnostic(
            "conductor_thermal",
            "EQUIPMENT_DATA_READY",
            "CONDUCTOR_THERMAL_PARAMETERS_DECLARED",
            "INFO",
            f"{branch_type.title()} {equipment_id} has explicit thermal parameters for every declared conductor.",
            boundary="A thermal run still requires explicit ambient/environment conditions, conductor-current history, duration and a supported study configuration.",
        ))

    if system.shunt_admittance_matrix_siemens_per_km is None:
        findings.append(_diagnostic(
            "phase_domain_shunt",
            "NOT_SUPPLIED",
            "PHYSICAL_SHUNT_MATRIX_NOT_SUPPLIED",
            "INFO",
            f"{branch_type.title()} {equipment_id} has no physical shunt-admittance matrix; no shunt data is inferred.",
            boundary="Series-matrix preparation remains distinct from a model requiring distributed or lumped physical shunt admittance.",
        ))
    else:
        findings.append(_diagnostic(
            "phase_domain_shunt",
            "EXPLICITLY_SUPPLIED",
            "PHYSICAL_SHUNT_MATRIX_AVAILABLE",
            "INFO",
            f"{branch_type.title()} {equipment_id} has an explicitly supplied physical shunt-admittance matrix.",
        ))

    return tuple(findings)


__all__ = ["assess_line_cable_study_applicability"]
