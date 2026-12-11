"""Regression coverage for shared Bus attachment connectivity lifecycle."""

import pytest

from core.model import Bus, EndpointReference
from core.network import (
    ConnectivityError,
    Network,
    SimpleWireConnection,
    TopologyEndpointReference,
)


def _network_with_buses():
    network = Network()
    for bus_id in ("BUS-A", "BUS-B", "BUS-C"):
        network.add_bus(Bus(bus_id, nominal_voltage_kv=11.0))
    return network


def _bus_endpoint(bus_id, attachment="attachment-0"):
    return TopologyEndpointReference.from_bus(
        EndpointReference.bus(bus_id, attachment)
    )


def _wire(connection_id, bus_a, bus_b):
    return SimpleWireConnection(
        connection_id,
        _bus_endpoint(*bus_a),
        _bus_endpoint(*bus_b),
    )


def test_one_bus_attachment_can_serve_multiple_independent_bus_connections():
    network = _network_with_buses()
    shared = _bus_endpoint("BUS-A", "attachment-0")
    first = _wire("WIRE-A-B", ("BUS-A", "attachment-0"), ("BUS-B", "attachment-0"))
    second = _wire("WIRE-A-C", ("BUS-A", "attachment-0"), ("BUS-C", "attachment-0"))

    network.add_simple_wire_connection(first)
    network.add_simple_wire_connection(second)

    incident = network.connectivity.connections_for_endpoint(shared)
    assert {item.connection_id for item in incident} == {"WIRE-A-B", "WIRE-A-C"}
    assert network.connectivity.contains("WIRE-A-B")
    assert network.connectivity.contains("WIRE-A-C")
    network.connectivity.validate(network)

    graph = network.rebuild_topology()
    assert {bus.id for bus in graph[network.get_by_identity("BUS-A")]} == {"BUS-B", "BUS-C"}


def test_duplicate_bus_connection_is_rejected_without_disturbing_existing_incidence():
    network = _network_with_buses()
    first = _wire("WIRE-A-B", ("BUS-A", "attachment-0"), ("BUS-B", "attachment-0"))
    reverse_duplicate = _wire("WIRE-B-A", ("BUS-B", "attachment-0"), ("BUS-A", "attachment-0"))
    network.add_simple_wire_connection(first)

    with pytest.raises(ConnectivityError, match="Duplicate Simple Wire relationship"):
        network.add_simple_wire_connection(reverse_duplicate)

    assert tuple(item.connection_id for item in network.connectivity.connections) == ("WIRE-A-B",)
    network.connectivity.validate(network)


def test_removing_one_bus_connection_preserves_other_shared_attachment_connections():
    network = _network_with_buses()
    shared = _bus_endpoint("BUS-A", "attachment-0")
    network.add_simple_wire_connection(
        _wire("WIRE-A-B", ("BUS-A", "attachment-0"), ("BUS-B", "attachment-0"))
    )
    network.add_simple_wire_connection(
        _wire("WIRE-A-C", ("BUS-A", "attachment-0"), ("BUS-C", "attachment-0"))
    )

    removed = network.remove_simple_wire_connection("WIRE-A-B")

    assert removed.connection_id == "WIRE-A-B"
    remaining = network.connectivity.connections_for_endpoint(shared)
    assert tuple(item.connection_id for item in remaining) == ("WIRE-A-C",)
    assert network.connectivity.contains("WIRE-A-C")
    network.connectivity.validate(network)

    graph = network.rebuild_topology()
    assert {bus.id for bus in graph[network.get_by_identity("BUS-A")]} == {"BUS-C"}


def test_shared_bus_attachment_connections_survive_network_save_reopen():
    from core.persistence.network_serializer import deserialize_network, serialize_network

    network = _network_with_buses()
    network.add_simple_wire_connection(
        _wire("WIRE-A-B", ("BUS-A", "attachment-0"), ("BUS-B", "attachment-0"))
    )
    network.add_simple_wire_connection(
        _wire("WIRE-A-C", ("BUS-A", "attachment-0"), ("BUS-C", "attachment-0"))
    )

    reopened = deserialize_network(serialize_network(network))
    shared = _bus_endpoint("BUS-A", "attachment-0")

    assert {
        item.connection_id
        for item in reopened.connectivity.connections_for_endpoint(shared)
    } == {"WIRE-A-B", "WIRE-A-C"}
    reopened.connectivity.validate(reopened)
    graph = reopened.rebuild_topology()
    assert {bus.id for bus in graph[reopened.get_by_identity("BUS-A")]} == {
        "BUS-B",
        "BUS-C",
    }
