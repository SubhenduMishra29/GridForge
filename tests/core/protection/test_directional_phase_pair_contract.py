"""Regression coverage for the explicit live ANSI 67 phase-pair contract."""

import pytest

from core.protection.directional.directional_relay import DirectionalProtectionSettings
from core.protection.factory import ProtectionFactory
from core.protection.project_configuration import ProtectionFunctionConfiguration


def _polarization(**overrides):
    values = {
        "schema": 2,
        "current_phase": "A",
        "voltage_phase_pair": "BC",
        "characteristic": "PHASE_ANGLE_COMPARATOR",
        "forward_angle_deg": 90.0,
        "operating_tolerance_deg": 30.0,
    }
    values.update(overrides)
    return values


def _configuration(polarization):
    return ProtectionFunctionConfiguration(
        element_id="P67-1",
        relay_id="RLY-1",
        function_code="67",
        settings={
            "pickup": 1.0,
            "directional_polarization": polarization,
        },
        input_channel_ids={
            "current": "CT-A-SEC",
            "voltage": "PT-BC-SEC",
        },
    )


def test_ansi67_configuration_normalizes_and_persists_explicit_phase_pair():
    configuration = _configuration(_polarization(
        current_phase="a",
        voltage_phase_pair="bc",
        characteristic="phase_angle_comparator",
    ))

    contract = configuration.settings["directional_polarization"]
    assert contract["current_phase"] == "A"
    assert contract["voltage_phase_pair"] == "BC"
    assert contract["characteristic"] == "PHASE_ANGLE_COMPARATOR"
    assert contract["forward_angle_deg"] == 90.0
    assert contract["operating_tolerance_deg"] == 30.0


@pytest.mark.parametrize(
    "overrides",
    [
        {"current_phase": "A", "voltage_phase_pair": "A"},
        {"current_phase": "B", "voltage_phase_pair": "AB"},
        {"current_phase": "N", "voltage_phase_pair": "BC"},
        {"schema": True},
        {"operating_tolerance_deg": 90.0},
        {"forward_angle_deg": float("nan")},
        {"characteristic": "MAXIMUM_TORQUE_ANGLE"},
    ],
)
def test_ansi67_configuration_rejects_unsupported_or_ambiguous_contract(overrides):
    with pytest.raises((TypeError, ValueError)):
        _configuration(_polarization(**overrides))


def test_ansi67_factory_translates_persisted_contract_into_typed_settings():
    configuration = _configuration(_polarization())
    settings = ProtectionFactory._build_settings(
        __import__(
            "core.protection.directional.directional_relay",
            fromlist=["DirectionalRelay"],
        ).DirectionalRelay,
        configuration.settings,
    )

    assert isinstance(settings, DirectionalProtectionSettings)
    assert settings.current_phase == "A"
    assert settings.voltage_phase_pair == "BC"
    assert settings.characteristic == "PHASE_ANGLE_COMPARATOR"
    assert settings.forward_angle == 90.0
    assert settings.tolerance == 30.0


def test_ansi67_typed_settings_reject_inconsistent_phase_pair():
    with pytest.raises(ValueError):
        DirectionalProtectionSettings(
            pickup=1.0,
            forward_angle=90.0,
            tolerance=30.0,
            current_phase="A",
            voltage_phase_pair="AB",
            characteristic="PHASE_ANGLE_COMPARATOR",
        )
