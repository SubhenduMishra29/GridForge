"""Regression coverage for the explicit live ANSI 67 phase-pair contract."""

import pytest

from core.protection.directional.directional_relay import DirectionalProtectionSettings, DirectionalRelay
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
        DirectionalRelay,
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


# Reference-basis identity tests use detached Core-shaped records so they
# exercise the canonicalization contract without constructing a Network.
from types import SimpleNamespace

from core.protection.directional.snapshot import directional_reference_basis_id


def _endpoint(equipment_id, role):
    return SimpleNamespace(equipment_id=equipment_id, terminal_role=role, id=f"{equipment_id}:{role}")


def _ct_channel(*, scale=1.0, channel_polarity=1.0, source_polarity="P1_P2", source_role="S1"):
    source = SimpleNamespace(
        id="CT-1", TYPE="CT", in_service=True, polarity=source_polarity, ratio=20.0,
        p1_endpoint=_endpoint("BUS-A", "P1"), p2_endpoint=_endpoint("BUS-B", "P2"),
    )
    return SimpleNamespace(
        id="CT-1-S1", signal_type=SimpleNamespace(value="CURRENT"), source=source,
        source_terminal=_endpoint("CT-1", source_role), secondary_terminal=None,
        phase=SimpleNamespace(value="A"), unit="A", scale=scale, polarity=channel_polarity,
    )


def _pt_channel(*, scale=1.0, channel_polarity=1.0, source_role="SECONDARY_A", return_role="SECONDARY_B"):
    source = SimpleNamespace(
        id="PT-1", TYPE="PT", in_service=True, voltage_ratio=100.0,
        phase_displacement_deg=0.0,
        primary_a_endpoint=_endpoint("BUS-B", "A"), primary_b_endpoint=_endpoint("BUS-C", "B"),
    )
    return SimpleNamespace(
        id="PT-1-BC", signal_type=SimpleNamespace(value="VOLTAGE"), source=source,
        source_terminal=_endpoint("PT-1", source_role), secondary_terminal=_endpoint("PT-1", return_role),
        phase=SimpleNamespace(value="BC"), unit="V", scale=scale, polarity=channel_polarity,
    )


def test_ansi67_ct_and_pt_reference_bases_are_distinct_and_physical():
    ct_basis = directional_reference_basis_id(_ct_channel())
    pt_basis = directional_reference_basis_id(_pt_channel())

    assert ct_basis != pt_basis
    assert "CT-1" in ct_basis
    assert "P1_P2" in ct_basis
    assert "PT-1" in pt_basis
    assert "SECONDARY_A" in pt_basis


def test_ansi67_reference_basis_changes_with_scale_polarity_and_terminal_orientation():
    baseline = directional_reference_basis_id(_pt_channel())
    assert directional_reference_basis_id(_pt_channel(scale=2.0)) != baseline
    assert directional_reference_basis_id(_pt_channel(channel_polarity=-1.0)) != baseline
    assert directional_reference_basis_id(_pt_channel(source_role="SECONDARY_B", return_role="SECONDARY_A")) != baseline


def test_ansi67_ct_reference_basis_changes_with_physical_polarity_and_secondary_terminal():
    baseline = directional_reference_basis_id(_ct_channel())
    assert directional_reference_basis_id(_ct_channel(source_polarity="P2_P1")) != baseline
    assert directional_reference_basis_id(_ct_channel(source_role="S2")) != baseline


def test_ansi67_reference_basis_fails_closed_without_physical_ratio_or_service():
    channel = _ct_channel()
    channel.source.ratio = None
    with pytest.raises(ValueError):
        directional_reference_basis_id(channel)
    channel = _ct_channel()
    channel.source.in_service = False
    with pytest.raises(ValueError):
        directional_reference_basis_id(channel)
