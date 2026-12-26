"""Network-wide aggregation of Line/Cable study-data applicability findings.

This is an equipment-coverage report, not a solver-preparation result. It
never mutates the Network, infers missing electrical data, or claims that
topology, sources, bases, fault definitions, or solver options are ready.
"""
from __future__ import annotations

from typing import Any

from core.model.cable import Cable
from core.model.line import Line

from .branch_conductor_applicability import assess_line_cable_study_applicability


_SUPPORTED_STUDIES = frozenset({
    "power_flow",
    "short_circuit_three_phase",
    "short_circuit_line_to_line",
    "short_circuit_unbalanced",
    "phase_domain_short_circuit",
    "conductor_thermal",
    "phase_domain_shunt",
})


def assess_network_line_cable_study_applicability(
    network: Any, study_id: str
) -> dict[str, Any]:
    """Aggregate equipment-local Line/Cable findings for one study family.

    equipment_data_status describes only active Line/Cable data coverage.
    It must not be interpreted as whole-network or solver readiness.
    """
    if network is None or not hasattr(network, "lines") or not hasattr(network, "cables"):
        raise TypeError("network must expose authoritative lines and cables collections.")
    normalized_study = str(study_id).strip().lower()
    if normalized_study not in _SUPPORTED_STUDIES:
        raise ValueError(
            f"Unsupported Line/Cable study family: {study_id!r}. "
            f"Expected one of: {', '.join(sorted(_SUPPORTED_STUDIES))}."
        )

    branches = tuple(
        sorted(
            (
                item for item in (*tuple(network.lines), *tuple(network.cables))
                if isinstance(item, (Line, Cable))
            ),
            key=lambda item: (str(item.element_type).lower(), str(item.id)),
        )
    )
    equipment_findings: list[dict[str, Any]] = []
    for branch in branches:
        matches = tuple(
            item for item in assess_line_cable_study_applicability(branch)
            if item["study_id"] == normalized_study
        )
        if (
            not matches
            and bool(getattr(branch, "in_service", True))
            and normalized_study == "phase_domain_shunt"
        ):
            matches = ({
                "study_id": normalized_study,
                "status": "BLOCKED",
                "code": "PHYSICAL_CONDUCTOR_SYSTEM_MISSING",
                "severity": "ERROR",
                "message": (
                    f"{type(branch).__name__} {branch.id} has no explicit physical "
                    "conductor system from which shunt-matrix availability can be assessed."
                ),
                "missing_data": ("physical conductor system",),
                "boundary": None,
            },)
        for finding in matches:
            equipment_findings.append({
                "equipment_id": str(branch.id),
                "equipment_type": str(branch.element_type).lower(),
                **finding,
            })

    active_count = sum(bool(getattr(item, "in_service", True)) for item in branches)
    blocked = sum(item["status"] == "BLOCKED" for item in equipment_findings)
    ready = sum(
        item["status"] in {"READY", "EQUIPMENT_DATA_READY", "EXPLICITLY_SUPPLIED"}
        for item in equipment_findings
    )
    not_applicable = sum(item["status"] == "NOT_APPLICABLE" for item in equipment_findings)

    if active_count == 0:
        status = "NO_ACTIVE_BRANCHES"
    elif blocked:
        status = "BLOCKED"
    elif ready:
        status = "EQUIPMENT_DATA_READY"
    else:
        status = "NOT_ASSESSED"

    return {
        "study_id": normalized_study,
        "equipment_data_status": status,
        "scope": "ACTIVE_LINE_CABLE_EQUIPMENT_DATA_ONLY",
        "active_line_cable_count": active_count,
        "total_line_cable_count": len(branches),
        "blocked_equipment_finding_count": blocked,
        "ready_equipment_finding_count": ready,
        "not_applicable_finding_count": not_applicable,
        "equipment_findings": tuple(equipment_findings),
        "whole_study_readiness": "NOT_ASSESSED",
        "whole_study_boundary": (
            "This report does not validate complete network topology, Bus voltage-base "
            "compatibility, study MVA base, source equivalents, fault connections, "
            "non-Line/Cable equipment, solver options, or numerical solver support. "
            "Use the authoritative study preparation workflow for those checks."
        ),
    }


__all__ = ["assess_network_line_cable_study_applicability"]
