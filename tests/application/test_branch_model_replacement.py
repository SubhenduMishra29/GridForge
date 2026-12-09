"""Contract tests for transactional Line/Cable branch model replacement."""

import pytest

from core.application.services.model_service import ModelService
from core.application.transaction import Transaction
from core.model.bus import Bus
from core.model.cable import Cable
from core.model.conductor import BranchConductorSystem, PhysicalConductor
from core.model.line import Line
from core.network.network import Network


def _network_with_buses():
    network = Network()
    source = Bus("BUS-A", name="Source", nominal_voltage_kv=11.0)
    target = Bus("BUS-B", name="Target", nominal_voltage_kv=11.0)
    network.add_bus(source)
    network.add_bus(target)
    return network, source, target


def test_line_to_cable_replacement_preserves_identity_endpoints_and_undo():
    network, source, target = _network_with_buses()
    original = Line(
        id="BR-1", endpoint_from=source, endpoint_to=target,
        resistance_ohm=0.12, reactance_ohm=0.24, name="Feeder",
    )
    network.add_line(original)
    transaction = Transaction()

    result = ModelService(network).replace_branch_model(
        branch_id="BR-1", expected_type="line", replacement_type="cable",
        endpoint_from=source, endpoint_to=target,
        parameters={"length_km": 1.2, "r1_ohm_per_km": 0.1, "x1_ohm_per_km": 0.2},
        transaction=transaction,
    )

    assert isinstance(result.value, Cable)
    assert result.value.id == "BR-1"
    assert result.value.from_terminal.endpoint is source
    assert result.value.to_terminal.endpoint is target
    assert network.get_by_identity("BR-1") is result.value

    transaction.undo_journal()[0]()
    assert network.get_by_identity("BR-1") is original
    assert original.from_terminal.endpoint is source
    assert original.to_terminal.endpoint is target


def test_cable_to_line_replacement_requires_explicit_line_parameters():
    network, source, target = _network_with_buses()
    original = Cable(
        "BR-2", endpoint_from=source, endpoint_to=target,
        length_km=0.8, r1_ohm_per_km=0.15, x1_ohm_per_km=0.3,
        name="Cable feeder",
    )
    network.add_cable(original)
    transaction = Transaction()

    result = ModelService(network).replace_branch_model(
        branch_id="BR-2", expected_type="cable", replacement_type="line",
        endpoint_from=source, endpoint_to=target,
        parameters={"resistance_ohm": 0.12, "reactance_ohm": 0.25},
        transaction=transaction,
    )

    assert isinstance(result.value, Line)
    assert result.value.id == "BR-2"
    assert result.value.from_terminal.endpoint is source
    assert result.value.to_terminal.endpoint is target


def test_branch_replacement_rejects_stale_endpoint_identity_without_mutation():
    network, source, target = _network_with_buses()
    original = Line(
        id="BR-3", endpoint_from=source, endpoint_to=target,
        resistance_ohm=0.12, reactance_ohm=0.24,
    )
    network.add_line(original)
    stale_source = Bus("BUS-A-STALE", name="Stale source", nominal_voltage_kv=11.0)
    transaction = Transaction()

    with pytest.raises(ValueError, match="Stale branch endpoints"):
        ModelService(network).replace_branch_model(
            branch_id="BR-3", expected_type="line", replacement_type="cable",
            endpoint_from=stale_source, endpoint_to=target,
            parameters={"length_km": 1.0, "r1_ohm_per_km": 0.1, "x1_ohm_per_km": 0.2},
            transaction=transaction,
        )

    assert network.get_by_identity("BR-3") is original
    assert transaction.undo_count == 0


def test_branch_replacement_rejects_incomplete_engineering_contract_without_mutation():
    network, source, target = _network_with_buses()
    original = Line(
        id="BR-4", endpoint_from=source, endpoint_to=target,
        resistance_ohm=0.12, reactance_ohm=0.24,
    )
    network.add_line(original)
    transaction = Transaction()

    with pytest.raises(ValueError, match="Cable replacement requires"):
        ModelService(network).replace_branch_model(
            branch_id="BR-4", expected_type="line", replacement_type="cable",
            endpoint_from=source, endpoint_to=target,
            parameters={"length_km": 1.0, "r1_ohm_per_km": 0.1},
            transaction=transaction,
        )

    assert network.get_by_identity("BR-4") is original
    assert transaction.undo_count == 0



def test_line_to_cable_replacement_allows_explicit_thermal_rating_override():
    network, source, target = _network_with_buses()
    original = Line(
        id="BR-5", endpoint_from=source, endpoint_to=target,
        resistance_ohm=0.12, reactance_ohm=0.24, rate_mva=5.0,
    )
    network.add_line(original)

    result = ModelService(network).replace_branch_model(
        branch_id="BR-5", expected_type="line", replacement_type="cable",
        endpoint_from=source, endpoint_to=target,
        parameters={
            "length_km": 1.0, "r1_ohm_per_km": 0.1,
            "x1_ohm_per_km": 0.2, "thermal_limit_mva": 8.0,
        },
        transaction=Transaction(),
    )

    assert isinstance(result.value, Cable)
    assert result.value.thermal_limit_mva == 8.0


def test_cable_to_line_replacement_allows_explicit_rate_override():
    network, source, target = _network_with_buses()
    original = Cable(
        "BR-6", endpoint_from=source, endpoint_to=target,
        length_km=0.8, r1_ohm_per_km=0.15, x1_ohm_per_km=0.3,
        thermal_limit_mva=5.0,
    )
    network.add_cable(original)

    result = ModelService(network).replace_branch_model(
        branch_id="BR-6", expected_type="cable", replacement_type="line",
        endpoint_from=source, endpoint_to=target,
        parameters={
            "resistance_ohm": 0.12, "reactance_ohm": 0.25,
            "rate_mva": 9.0,
        },
        transaction=Transaction(),
    )

    assert isinstance(result.value, Line)
    assert result.value.rate_mva == 9.0


@pytest.mark.parametrize(
    "parameters, message",
    [
        (
            {"length_km": 0.0, "r1_ohm_per_km": 0.1, "x1_ohm_per_km": 0.2},
            "length_km must be greater than zero",
        ),
        (
            {"length_km": 1.0, "r1_ohm_per_km": 0.0, "x1_ohm_per_km": 0.0},
            "impedance cannot be zero",
        ),
    ],
)
def test_line_to_cable_replacement_rejects_nonphysical_cable_values(parameters, message):
    network, source, target = _network_with_buses()
    original = Line(
        id="BR-7", endpoint_from=source, endpoint_to=target,
        resistance_ohm=0.12, reactance_ohm=0.24,
    )
    network.add_line(original)

    with pytest.raises(ValueError, match=message):
        ModelService(network).replace_branch_model(
            branch_id="BR-7", expected_type="line", replacement_type="cable",
            endpoint_from=source, endpoint_to=target,
            parameters=parameters, transaction=Transaction(),
        )

    assert network.get_by_identity("BR-7") is original



def _physical_conductor_system(length_km):
    conductors = (
        PhysicalConductor("PH-A", "A"),
        PhysicalConductor("PH-B", "B"),
    )
    return BranchConductorSystem(
        conductors=conductors,
        length_km=length_km,
        matrix_conductor_ids=("PH-A", "PH-B"),
        series_impedance_matrix_ohm_per_km=(
            (0.1 + 0.2j, 0.0 + 0.0j),
            (0.0 + 0.0j, 0.1 + 0.2j),
        ),
    )


def test_line_to_cable_preserves_matching_physical_conductor_inventory():
    network, source, target = _network_with_buses()
    inventory = _physical_conductor_system(1.2)
    original = Line(
        id="BR-PHYSICAL-1", endpoint_from=source, endpoint_to=target,
        resistance_ohm=0.12, reactance_ohm=0.24, conductor_system=inventory,
    )
    network.add_line(original)
    result = ModelService(network).replace_branch_model(
        branch_id="BR-PHYSICAL-1", expected_type="line", replacement_type="cable",
        endpoint_from=source, endpoint_to=target,
        parameters={"length_km": 1.2, "r1_ohm_per_km": 0.1, "x1_ohm_per_km": 0.2},
        transaction=Transaction(),
    )
    assert isinstance(result.value, Cable)
    assert result.value.conductor_system is inventory
    assert result.value.conductor_count == 2


def test_line_to_cable_rejects_mismatched_inventory_without_mutating_network():
    network, source, target = _network_with_buses()
    original = Line(
        id="BR-PHYSICAL-2", endpoint_from=source, endpoint_to=target,
        resistance_ohm=0.12, reactance_ohm=0.24,
        conductor_system=_physical_conductor_system(0.8),
    )
    network.add_line(original)
    transaction = Transaction()
    with pytest.raises(ValueError, match="inherited physical conductor inventory length"):
        ModelService(network).replace_branch_model(
            branch_id="BR-PHYSICAL-2", expected_type="line", replacement_type="cable",
            endpoint_from=source, endpoint_to=target,
            parameters={"length_km": 1.2, "r1_ohm_per_km": 0.1, "x1_ohm_per_km": 0.2},
            transaction=transaction,
        )
    assert network.get_by_identity("BR-PHYSICAL-2") is original
    assert transaction.undo_count == 0


def test_line_to_cable_requires_explicit_choice_to_clear_mismatched_inventory():
    network, source, target = _network_with_buses()
    original = Line(
        id="BR-PHYSICAL-3", endpoint_from=source, endpoint_to=target,
        resistance_ohm=0.12, reactance_ohm=0.24,
        conductor_system=_physical_conductor_system(0.8),
    )
    network.add_line(original)
    result = ModelService(network).replace_branch_model(
        branch_id="BR-PHYSICAL-3", expected_type="line", replacement_type="cable",
        endpoint_from=source, endpoint_to=target,
        parameters={
            "length_km": 1.2, "r1_ohm_per_km": 0.1, "x1_ohm_per_km": 0.2,
            "clear_conductor_system": True,
        },
        transaction=Transaction(),
    )
    assert isinstance(result.value, Cable)
    assert result.value.conductor_system is None
    assert result.value.conductor_count == 1


def test_cable_to_line_preserves_physical_conductor_inventory():
    network, source, target = _network_with_buses()
    inventory = _physical_conductor_system(0.8)
    original = Cable(
        "BR-PHYSICAL-4", endpoint_from=source, endpoint_to=target,
        length_km=0.8, r1_ohm_per_km=0.15, x1_ohm_per_km=0.3,
        conductor_count=2, conductor_system=inventory,
    )
    network.add_cable(original)
    result = ModelService(network).replace_branch_model(
        branch_id="BR-PHYSICAL-4", expected_type="cable", replacement_type="line",
        endpoint_from=source, endpoint_to=target,
        parameters={"resistance_ohm": 0.12, "reactance_ohm": 0.25},
        transaction=Transaction(),
    )
    assert isinstance(result.value, Line)
    assert result.value.conductor_system is inventory
