from types import SimpleNamespace

import pytest

from core.application.errors import ValidationError
from core.application.services.electrical_insertion_service import ElectricalInsertionService
from core.application.services.insertion_contract import INSERTION_CONTRACTS
from core.application.transaction import Transaction
from core.application.commands.insertion_commands import AttachVoltageInstrumentShuntCommand, PrimaryConnectionArrangement
from core.model.endpoint_reference import EndpointReference
from core.application.bootstrap import create_application
from core.model import Bus
from core.network import (
    Network,
    PhaseDomainConductorNode,
    PhaseDomainNodeKind,
    SimpleWireConnection,
    TopologyEndpointReference,
    VoltageInstrumentMeasurementAssociationResolver,
)


@pytest.mark.parametrize("equipment_type", ("potential_transformer", "cvt"))
def test_voltage_transformer_contract_is_shunt_primary(equipment_type):
    contract = INSERTION_CONTRACTS[equipment_type]
    assert contract.insertion_mode == "SHUNT_PRIMARY"


def test_current_transformer_remains_series_primary():
    assert INSERTION_CONTRACTS["current_transformer"].insertion_mode == "SERIES_PRIMARY"


@pytest.mark.parametrize("equipment_type", ("potential_transformer", "cvt"))
def test_series_insertion_service_rejects_voltage_transformer_before_topology_access(equipment_type):
    service = ElectricalInsertionService(command_executor=lambda *_: pytest.fail("No command may execute."))
    command = SimpleNamespace(payload={"equipment_type": equipment_type})
    context = SimpleNamespace(network=object())

    with pytest.raises(ValidationError, match="shunt-connected") as error:
        service.execute(command, context, Transaction())

    assert error.value.code == "SHUNT_INSTRUMENT_REQUIRES_ATTACHMENT"



def _shunt_command(**overrides):
    values = dict(
        equipment_type="potential_transformer",
        primary_endpoint_a=EndpointReference.bus("BUS-1", "attachment-0"),
        primary_endpoint_b=EndpointReference.bus("BUS-2", "attachment-0"),
        insertion_position=(10.0, 20.0),
        creation_parameters={"primary_voltage_kv": 11.0, "secondary_voltage_v": 110.0},
        primary_connection_arrangement=PrimaryConnectionArrangement.PHASE_TO_PHASE,
        primary_conductor_role_a="A",
        primary_conductor_role_b="B",
    )
    values.update(overrides)
    return AttachVoltageInstrumentShuntCommand(**values)


def test_pt_cvt_shunt_command_carries_explicit_primary_arrangement_and_roles():
    command = _shunt_command()
    assert command.payload["primary_connection_arrangement"] == "PHASE_TO_PHASE"
    assert command.payload["primary_conductor_role_a"] == "A"
    assert command.payload["primary_conductor_role_b"] == "B"


def test_pt_cvt_shunt_command_rejects_arrangement_without_both_conductor_roles():
    with pytest.raises(ValueError, match="supplied together"):
        _shunt_command(primary_conductor_role_b=None)


def test_pt_cvt_shunt_command_rejects_duplicate_or_unsupported_conductor_roles():
    with pytest.raises(ValueError, match="distinct"):
        _shunt_command(primary_conductor_role_b="A")
    with pytest.raises(ValueError, match="A, B, C or N"):
        _shunt_command(primary_conductor_role_b="PE")


def test_pt_cvt_shunt_command_rejects_partial_roles_without_arrangement():
    with pytest.raises(ValueError, match="supplied together"):
        _shunt_command(
            primary_connection_arrangement=None,
            primary_conductor_role_a="A",
            primary_conductor_role_b=None,
        )


class _RecordingPhaseGraph:
    def __init__(self, *, reject_role=None):
        self.calls = []
        self.reject_role = reject_role

    def require_unique_topology_node(self, reference, *, conductor_role):
        self.calls.append((reference, conductor_role))
        if conductor_role == self.reject_role:
            raise ValueError(f"no unique {conductor_role} conductor node")


class _PhaseGraphNetwork:
    def __init__(self, graph):
        self.graph = graph

    def build_phase_domain_conductor_snapshot(self):
        return self.graph


@pytest.mark.parametrize(
    "arrangement, role_a, role_b",
    (
        (PrimaryConnectionArrangement.PHASE_TO_PHASE, "A", "B"),
        (PrimaryConnectionArrangement.PHASE_TO_NEUTRAL, "C", "N"),
    ),
)
def test_pt_cvt_primary_phase_mapping_resolves_each_explicit_endpoint_role(
    arrangement, role_a, role_b
):
    graph = _RecordingPhaseGraph()
    ElectricalInsertionService._validate_shunt_primary_phase_mapping(
        network=_PhaseGraphNetwork(graph),
        endpoint_a=EndpointReference.bus("BUS-1", "attachment-0"),
        endpoint_b=EndpointReference.bus("BUS-2", "attachment-1"),
        arrangement=arrangement,
        conductor_role_a=role_a,
        conductor_role_b=role_b,
    )
    assert [role for _, role in graph.calls] == [role_a, role_b]


def test_pt_cvt_primary_phase_mapping_rejects_missing_or_ambiguous_core_conductor():
    graph = _RecordingPhaseGraph(reject_role="B")
    with pytest.raises(ValidationError) as error:
        ElectricalInsertionService._validate_shunt_primary_phase_mapping(
            network=_PhaseGraphNetwork(graph),
            endpoint_a=EndpointReference.bus("BUS-1", "attachment-0"),
            endpoint_b=EndpointReference.bus("BUS-2", "attachment-1"),
            arrangement=PrimaryConnectionArrangement.PHASE_TO_PHASE,
            conductor_role_a="A",
            conductor_role_b="B",
        )
    assert error.value.code == "SHUNT_PRIMARY_PHASE_MAPPING_INVALID"


def test_pt_cvt_primary_phase_mapping_rejects_phase_to_earth_until_typed_equipment_endpoint_exists():
    with pytest.raises(ValidationError) as error:
        ElectricalInsertionService._validate_shunt_primary_phase_mapping(
            network=_PhaseGraphNetwork(_RecordingPhaseGraph()),
            endpoint_a=EndpointReference.bus("BUS-1", "attachment-0"),
            endpoint_b=EndpointReference.bus("BUS-2", "attachment-1"),
            arrangement=PrimaryConnectionArrangement.PHASE_TO_EARTH,
            conductor_role_a="A",
            conductor_role_b="EARTH",
        )
    assert error.value.code == "SHUNT_PRIMARY_PHASE_MAPPING_INVALID"


def test_pt_cvt_primary_phase_mapping_requires_explicit_arrangement_and_roles():
    with pytest.raises(ValidationError) as error:
        ElectricalInsertionService._validate_shunt_primary_phase_mapping(
            network=_PhaseGraphNetwork(_RecordingPhaseGraph()),
            endpoint_a=EndpointReference.bus("BUS-1", "attachment-0"),
            endpoint_b=EndpointReference.bus("BUS-2", "attachment-1"),
            arrangement=None,
            conductor_role_a="A",
            conductor_role_b=None,
        )
    assert error.value.code == "SHUNT_PRIMARY_PHASE_MAPPING_REQUIRED"


def test_pt_cvt_primary_mapping_uses_exact_core_bus_attachment_and_phase_role():
    from core.network.phase_domain_conductor_network import (
        PhaseDomainConductorNetwork,
        PhaseDomainConductorNode,
        PhaseDomainNodeKind,
    )
    from core.network.topology_endpoint_reference import TopologyEndpointReference

    endpoint_a = EndpointReference.bus("BUS-1", "attachment-0")
    endpoint_b = EndpointReference.bus("BUS-2", "attachment-1")
    graph = PhaseDomainConductorNetwork(
        project_id="PROJECT-1",
        activation_generation=1,
        topology_revision=7,
        nodes=(
            PhaseDomainConductorNode(
                node_id="bus-1-A",
                kind=PhaseDomainNodeKind.BUS_CONDUCTOR,
                conductor_role="A",
                conductor_id="BUS-1:A",
                bus_id="BUS-1",
                topology_reference=TopologyEndpointReference.from_bus(endpoint_a),
            ),
            PhaseDomainConductorNode(
                node_id="bus-2-B",
                kind=PhaseDomainNodeKind.BUS_CONDUCTOR,
                conductor_role="B",
                conductor_id="BUS-2:B",
                bus_id="BUS-2",
                topology_reference=TopologyEndpointReference.from_bus(endpoint_b),
            ),
        ),
        connections=(),
    )

    ElectricalInsertionService._validate_shunt_primary_phase_mapping(
        network=_PhaseGraphNetwork(graph),
        endpoint_a=endpoint_a,
        endpoint_b=endpoint_b,
        arrangement=PrimaryConnectionArrangement.PHASE_TO_PHASE,
        conductor_role_a="A",
        conductor_role_b="B",
    )


def test_pt_cvt_primary_mapping_rejects_wrong_bus_attachment_even_when_bus_has_phase():
    from core.network.phase_domain_conductor_network import (
        PhaseDomainConductorNetwork,
        PhaseDomainConductorNode,
        PhaseDomainNodeKind,
    )
    from core.network.topology_endpoint_reference import TopologyEndpointReference

    endpoint_a = EndpointReference.bus("BUS-1", "attachment-0")
    endpoint_b = EndpointReference.bus("BUS-2", "attachment-1")
    wrong_endpoint_b = EndpointReference.bus("BUS-2", "attachment-2")
    graph = PhaseDomainConductorNetwork(
        project_id="PROJECT-1",
        activation_generation=1,
        topology_revision=7,
        nodes=(
            PhaseDomainConductorNode(
                node_id="bus-1-A",
                kind=PhaseDomainNodeKind.BUS_CONDUCTOR,
                conductor_role="A",
                conductor_id="BUS-1:A",
                bus_id="BUS-1",
                topology_reference=TopologyEndpointReference.from_bus(endpoint_a),
            ),
            PhaseDomainConductorNode(
                node_id="bus-2-B",
                kind=PhaseDomainNodeKind.BUS_CONDUCTOR,
                conductor_role="B",
                conductor_id="BUS-2:B",
                bus_id="BUS-2",
                topology_reference=TopologyEndpointReference.from_bus(wrong_endpoint_b),
            ),
        ),
        connections=(),
    )

    with pytest.raises(ValidationError) as error:
        ElectricalInsertionService._validate_shunt_primary_phase_mapping(
            network=_PhaseGraphNetwork(graph),
            endpoint_a=endpoint_a,
            endpoint_b=endpoint_b,
            arrangement=PrimaryConnectionArrangement.PHASE_TO_PHASE,
            conductor_role_a="A",
            conductor_role_b="B",
        )
    assert error.value.code == "SHUNT_PRIMARY_PHASE_MAPPING_INVALID"

def _network_with_phase_endpoints():
    network = Network()
    for bus_id in ("BUS-1", "BUS-2", "BUS-3", "BUS-4"):
        network.add_bus(Bus(bus_id, nominal_voltage_kv=11.0))
    endpoint_a = EndpointReference.bus("BUS-1", "attachment-0")
    endpoint_b = EndpointReference.bus("BUS-2", "attachment-1")
    network.add_phase_domain_node(PhaseDomainConductorNode(
        node_id="BUS-1-A",
        kind=PhaseDomainNodeKind.BUS_CONDUCTOR,
        conductor_role="A",
        conductor_id="BUS-1:A",
        bus_id="BUS-1",
        topology_reference=TopologyEndpointReference.from_bus(endpoint_a),
    ))
    network.add_phase_domain_node(PhaseDomainConductorNode(
        node_id="BUS-2-B",
        kind=PhaseDomainNodeKind.BUS_CONDUCTOR,
        conductor_role="B",
        conductor_id="BUS-2:B",
        bus_id="BUS-2",
        topology_reference=TopologyEndpointReference.from_bus(endpoint_b),
    ))
    feeder_a = TopologyEndpointReference.from_bus(
        EndpointReference.bus("BUS-3", "attachment-0")
    )
    feeder_b = TopologyEndpointReference.from_bus(
        EndpointReference.bus("BUS-4", "attachment-1")
    )
    network.add_simple_wire_connection(SimpleWireConnection(
        "EXISTING-FEEDER",
        feeder_a,
        feeder_b,
    ))
    return network, endpoint_a, endpoint_b


@pytest.mark.parametrize(
    ("equipment_type", "equipment_id", "creation_parameters"),
    (
        (
            "potential_transformer",
            "PT-SHUNT-INTEGRATION",
            {"primary_voltage_kv": 11.0, "secondary_voltage_v": 110.0},
        ),
        (
            "cvt",
            "CVT-SHUNT-INTEGRATION",
            {
                "rated_primary_voltage_kv": 11.0,
                "rated_secondary_voltage_v": 110.0,
                "frequency_hz": 50.0,
                "polarity": "NORMAL",
            },
        ),
    ),
)
def test_pt_cvt_shunt_attachment_commits_two_independent_leads_without_splitting_feeder(
    equipment_type, equipment_id, creation_parameters
):
    network, endpoint_a, endpoint_b = _network_with_phase_endpoints()
    app = create_application(network)
    command = AttachVoltageInstrumentShuntCommand(
        equipment_type=equipment_type,
        equipment_id=equipment_id,
        primary_endpoint_a=endpoint_a,
        primary_endpoint_b=endpoint_b,
        insertion_position=(100.0, 120.0),
        creation_parameters=creation_parameters,
        primary_connection_arrangement=PrimaryConnectionArrangement.PHASE_TO_PHASE,
        primary_conductor_role_a="A",
        primary_conductor_role_b="B",
    )

    result = app.execute(command)

    assert result.success, result.message
    assert network.get_by_identity(equipment_id) is result.value
    assert network.connectivity.contains("EXISTING-FEEDER")
    assert network.connectivity.contains(f"SHUNT-{command.command_id.hex}-A")
    assert network.connectivity.contains(f"SHUNT-{command.command_id.hex}-B")
    assert len(network.connectivity.connections_for_endpoint(
        TopologyEndpointReference.from_bus(endpoint_a)
    )) == 1
    assert len(network.connectivity.connections_for_endpoint(
        TopologyEndpointReference.from_bus(endpoint_b)
    )) == 1
    association = VoltageInstrumentMeasurementAssociationResolver(network).resolve(equipment_id)
    assert association.primary_a_conductor_role == "A"
    assert association.primary_b_conductor_role == "B"
    assert association.primary_connection_arrangement == "PHASE_TO_PHASE"

