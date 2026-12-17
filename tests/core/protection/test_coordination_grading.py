"""Headless contract tests for conservative Protection coordination grading.

These tests exercise only the pure Core grader. They do not execute Protection
functions, dispatch trips, or mutate breaker state.
"""

import pytest

from core.protection.coordination_grading import (
    CoordinationPair,
    CoordinationRelayCharacteristic,
    FaultCurrentScenario,
    RelayOperatingTimeEnvelope,
    grade_protection_coordination,
)


def _functions():
    return (
        CoordinationRelayCharacteristic(
            function_id="DOWNSTREAM",
            pickup_current_a=100.0,
            curve_standard="IEC",
            curve="SI",
            time_dial=1.0,
        ),
        CoordinationRelayCharacteristic(
            function_id="UPSTREAM",
            pickup_current_a=100.0,
            curve_standard="IEC",
            curve="SI",
            time_dial=2.0,
        ),
    )


def _envelopes(*, downstream_current=200.0, upstream_current=300.0):
    return {
        "DOWNSTREAM": RelayOperatingTimeEnvelope(
            function_id="DOWNSTREAM",
            current_a=downstream_current,
            minimum_time_s=0.30,
            maximum_time_s=0.40,
            evidence_reference="TEST-DOWNSTREAM",
        ),
        "UPSTREAM": RelayOperatingTimeEnvelope(
            function_id="UPSTREAM",
            current_a=upstream_current,
            minimum_time_s=0.80,
            maximum_time_s=0.90,
            evidence_reference="TEST-UPSTREAM",
        ),
    }


def _grade(*, envelopes=None, maximum_clearing_time=0.20):
    pair = CoordinationPair(
        downstream_function_id="DOWNSTREAM",
        upstream_function_id="UPSTREAM",
        downstream_breaker_clearing_time_s=0.10,
        required_cti_s=0.15,
        downstream_breaker_clearing_time_max_s=maximum_clearing_time,
    )
    scenario = FaultCurrentScenario(
        scenario_id="SCENARIO-1",
        function_currents_a={"DOWNSTREAM": 200.0, "UPSTREAM": 300.0},
        function_timing_envelopes=_envelopes() if envelopes is None else envelopes,
    )
    return grade_protection_coordination(
        functions=_functions(),
        pairs=(pair,),
        scenarios=(scenario,),
    ).grades[0]


def test_timing_envelopes_are_assessed_at_exact_scenario_currents():
    grade = _grade()

    assert grade.tolerance_status == "COORDINATED_WITH_TOLERANCE"
    assert grade.downstream_timing_envelope.current_a == grade.downstream_current_a
    assert grade.upstream_timing_envelope.current_a == grade.upstream_current_a


def test_nearby_but_not_exact_timing_envelope_current_is_not_evaluable():
    envelopes = _envelopes(downstream_current=200.00000001)

    grade = _grade(envelopes=envelopes)

    assert grade.tolerance_status == "TOLERANCE_NOT_EVALUABLE"
    assert grade.tolerance_available_cti_s is None
    assert "does not match" in grade.tolerance_reason


def test_conservative_cti_uses_maximum_downstream_breaker_clearing_time():
    grade = _grade()

    # Upstream minimum time - downstream maximum time - maximum clearing time.
    assert grade.tolerance_available_cti_s == pytest.approx(0.80 - 0.40 - 0.20)
    assert grade.tolerance_available_cti_s != pytest.approx(0.80 - 0.40 - 0.10)
    assert grade.downstream_breaker_clearing_time_max_s == pytest.approx(0.20)


@pytest.mark.parametrize(
    ("missing_evidence", "expected_max_clearing"),
    [
        ("downstream_envelope", 0.20),
        ("upstream_envelope", 0.20),
        ("maximum_clearing_time", None),
    ],
)
def test_missing_timing_or_breaker_evidence_is_not_assessed(
    missing_evidence,
    expected_max_clearing,
):
    envelopes = _envelopes()
    if missing_evidence == "downstream_envelope":
        envelopes.pop("DOWNSTREAM")
    elif missing_evidence == "upstream_envelope":
        envelopes.pop("UPSTREAM")

    grade = _grade(
        envelopes=envelopes,
        maximum_clearing_time=expected_max_clearing,
    )

    assert grade.tolerance_status == "NOT_ASSESSED"
    assert grade.tolerance_available_cti_s is None
