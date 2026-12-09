from __future__ import annotations

from types import SimpleNamespace

from core.analysis.transient_network import TransientNetworkSolver


def _branch(identity: str, first: str, second: str):
    return SimpleNamespace(branch_id=identity, from_bus_id=first, to_bus_id=second, in_service=True)


def test_partition_is_deterministic_and_classifies_source_less_islands():
    state = SimpleNamespace(
        branches=(_branch("L-AB", "A", "B"), _branch("L-CD", "C", "D")),
        transformers=(), shunts=(),
        breaker_states={"CB-DE": True}, switch_available_states={"CB-DE": True},
        switch_connections={"CB-DE": ("D", "E")}, topology_revision=12, active_fault=None,
        is_element_conducting=lambda identity, default=True: default,
        is_machine_connected=lambda identity: True,
    )
    machines = SimpleNamespace(machines=(SimpleNamespace(machine_id="G-A", bus_id="A"),))
    buses = {key: index for index, key in enumerate(("A", "B", "C", "D", "E", "F"))}

    first = TransientNetworkSolver._partition_islands(state, machines, buses, tuple(buses))
    second = TransientNetworkSolver._partition_islands(state, machines, buses, tuple(buses))

    assert first == second
    assert [item["bus_ids"] for item in first] == [("A", "B"), ("C", "D", "E"), ("F",)]
    assert [item["supported_dynamic_source_present"] for item in first] == [True, False, False]
    assert first[0]["source_ids"] == ("G-A",)
    assert first[1]["source_classification"] == "NO_SUPPORTED_DYNAMIC_SOURCE"
    assert all(item["topology_revision"] == 12 for item in first)


def test_unavailable_closed_switch_does_not_join_detached_islands():
    state = SimpleNamespace(
        branches=(), transformers=(), shunts=(),
        breaker_states={"CB-AB": True}, switch_available_states={"CB-AB": False},
        switch_connections={"CB-AB": ("A", "B")}, topology_revision=4, active_fault=None,
        is_element_conducting=lambda identity, default=True: default,
        is_machine_connected=lambda identity: True,
    )
    machines = SimpleNamespace(machines=())
    buses = {"A": 0, "B": 1}

    result = TransientNetworkSolver._partition_islands(state, machines, buses, ("A", "B"))

    assert [item["bus_ids"] for item in result] == [("A",), ("B",)]
