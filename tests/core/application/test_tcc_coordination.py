from types import SimpleNamespace
from uuid import uuid4

import pytest

from core.application.protection_study import ProtectionStudyResult
from core.application.tcc_coordination import TCCCoordinationEngine, TCCDeviceCurve
from core.protection.coordination_grading import (
    CoordinationGrade,
    ProtectionCoordinationReport,
)
from core.protection.tcc_provider_contract import (
    TCCCharacteristicPoint,
    TCCCharacteristicResult,
    TCCDeviceFamily,
)
from core.solver.short_circuit.result import ShortCircuitStatus


def _curve(device_id, function_id, family=TCCDeviceFamily.OVERCURRENT_RELAY):
    return TCCDeviceCurve(
        device_id=device_id,
        function_id=function_id,
        device_family=family,
        characteristic=TCCCharacteristicResult(
            provider_id="test.provider",
            provider_version="1",
            standard="IEC",
            characteristic_id=f"curve:{device_id}",
            points=(
                TCCCharacteristicPoint(100.0, 10.0),
                TCCCharacteristicPoint(1000.0, 1.0),
            ),
            source_evidence_ids=("approved-setting-revision",),
        ),
    )


def _study(measurement_snapshot=False):
    grade = CoordinationGrade(
        downstream_function_id="F1",
        upstream_function_id="F2",
        scenario_id="FAULT-1",
        downstream_current_a=500.0,
        upstream_current_a=500.0,
        downstream_operating_time_s=2.0,
        upstream_operating_time_s=5.0,
        downstream_breaker_clearing_time_s=0.2,
        available_cti_s=2.8,
        required_cti_s=0.3,
        status="COORDINATED",
        reason="Required CTI is met.",
        tolerance_available_cti_s=2.0,
        tolerance_status="COORDINATED_WITH_TOLERANCE",
        tolerance_reason="Conservative timing bounds meet the required CTI.",
    )
    report = ProtectionCoordinationReport(grades=(grade,))
    scenario = SimpleNamespace(
        success=True,
        status=ShortCircuitStatus.COMPLETE,
        measurement_contributions_complete=True,
        execution=SimpleNamespace(diagnostics=()),
        coordination_diagnostics=(),
        coordination_report=report,
        transient_coordination_diagnostics=(),
        transient_coordination_report=None,
        diagnostics=(),
    )
    study = object.__new__(ProtectionStudyResult)
    values = {
        "study_id": uuid4(),
        "project_id": "P1",
        "activation_generation": 1,
        "source_revision": SimpleNamespace(model_revision=7),
        "topology_revision": 9,
        "evaluation_time": 1.0,
        "scenario_id": None,
        "configuration_fingerprint": "fingerprint",
        "execution": SimpleNamespace(diagnostics=(), element_cycle_outcomes=()),
        "fault_scenarios": () if measurement_snapshot else (scenario,),
        "measurement_snapshot_evaluated": measurement_snapshot,
        "dependency_fingerprints": {},
        "dependency_snapshot_status": "complete",
        "evaluation_scope": "NON_OPERATING_STUDY",
        "dependency_diagnostics": (),
    }
    for name, value in values.items():
        object.__setattr__(study, name, value)
    return study


def test_build_projects_multiple_curves_and_exact_study_grades():
    result = TCCCoordinationEngine.build(_study(), (_curve("D1", "F1"), _curve("D2", "F2")))
    assert len(result.curves) == 2
    assert len(result.grades) == 1
    assert (result.current_min_a, result.current_max_a) == (100.0, 1000.0)
    assert (result.time_min_s, result.time_max_s) == (1.0, 10.0)
    assert result.binding.project_id == "P1"


def test_build_rejects_missing_function_curve():
    with pytest.raises(ValueError, match="missing validated curves"):
        TCCCoordinationEngine.build(_study(), (_curve("D1", "F1"),))


def test_build_rejects_measurement_only_study():
    with pytest.raises(ValueError, match="explicit fault-scenario"):
        TCCCoordinationEngine.build(
            _study(measurement_snapshot=True),
            (_curve("D1", "F1"), _curve("D2", "F2")),
        )


def test_device_curve_requires_protection_function_for_relay():
    with pytest.raises(ValueError, match="exact Protection function"):
        TCCDeviceCurve(
            device_id="D1",
            device_family=TCCDeviceFamily.OVERCURRENT_RELAY,
            characteristic=_curve("D1", "F1").characteristic,
        )
