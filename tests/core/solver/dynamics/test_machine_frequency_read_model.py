from __future__ import annotations

import numpy as np

from core.solver.dynamics.transient_stability import TransientStabilityResult


def _result(*, nominal_frequency_hz: float | None = 50.0, layout=None, states=None):
    state_values = np.asarray(
        states if states is not None else [[0.0, 0.0, 0.0, 0.0], [0.1, 0.02, -0.1, -0.01]],
        dtype=float,
    )
    metadata = {
        "schema_version": 1,
        "nominal_frequency_hz": nominal_frequency_hz,
        "machine_state_slices": layout if layout is not None else {
            "G-A": {"start": 0, "stop": 2},
            "G-B": {"start": 2, "stop": 4},
        },
    }
    return TransientStabilityResult(
        time=np.asarray([0.0, 0.1]),
        states=state_values,
        terminal_voltages=({}, {}),
        electrical_powers=({}, {}),
        provenance={"machine_frequency": metadata},
    )


def test_machine_frequency_uses_nominal_frequency_and_per_unit_speed_deviation():
    result = _result()
    model = result.machine_frequency_read_model

    assert model.status == "AVAILABLE"
    assert model.nominal_frequency_hz == 50.0
    assert model.samples[0] == {"G-A": 50.0, "G-B": 50.0}
    assert model.samples[1] == {"G-A": 51.0, "G-B": 49.5}
    assert model.coi_status == "UNAVAILABLE_REQUIRES_ISLAND_PARTITION_AND_MACHINE_MVA_BASES"


def test_machine_frequency_samples_are_immutable_and_time_aligned():
    model = _result().machine_frequency_read_model

    assert np.array_equal(model.time, np.asarray([0.0, 0.1]))
    assert not model.time.flags.writeable
    try:
        model.samples[0]["G-A"] = 60.0
    except TypeError:
        pass
    else:
        raise AssertionError("Frequency sample mappings must be immutable.")


def test_unsupported_machine_state_layout_is_explicitly_unavailable():
    result = _result(layout={"G-A": {"start": 0, "stop": 3}}, states=[[0.0, 0.0, 0.0], [0.1, 0.01, 0.0]])

    model = result.machine_frequency_read_model

    assert model.status == "UNAVAILABLE"
    assert "G-A" in model.unavailable_machines
    assert model.samples == ({}, {})


def test_missing_nominal_frequency_does_not_fabricate_a_frequency():
    model = _result(nominal_frequency_hz=None).machine_frequency_read_model

    assert model.status == "UNAVAILABLE"
    assert model.samples == ({}, {})
    assert set(model.unavailable_machines) == {"G-A", "G-B"}



def test_transient_result_exposes_disconnection_separately_from_zero_power():
    from core.solver.dynamics.dae_solver import AlgebraicNetworkSolution

    quality = AlgebraicNetworkSolution(
        bus_voltages={"BUS-1": 0j},
        status="UNVERIFIED",
        accepted=True,
        quality_verified=False,
        solver_name="test-fixture",
        simulation_time=0.0,
        study_provenance={
            "machine_connection_states": {"G-1": False},
            "machine_connection_paths": {"G-1": ("CB-1", "DS-1")},
        },
    )
    result = TransientStabilityResult(
        time=np.asarray([0.0]),
        states=np.zeros((1, 2)),
        terminal_voltages=({"BUS-1": 0j},),
        electrical_powers=({"G-1": (0.0, 0.0)},),
        algebraic_quality=(quality,),
    )

    assert result.electrical_powers[0]["G-1"] == (0.0, 0.0)
    assert result.machine_connection_states == ({"G-1": False},)
    assert result.algebraic_quality[0].study_provenance["machine_connection_paths"]["G-1"] == ("CB-1", "DS-1")


def test_machine_frequency_read_model_calculates_independent_island_coi_with_machine_mva_bases():
    from core.solver.dynamics.dae_solver import AlgebraicNetworkSolution

    time = np.asarray([0.0, 0.1])
    states = np.asarray([
        [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        [0.1, 0.02, -0.1, -0.02, 0.0, -0.04],
    ])
    layout = {
        "G-A": {"start": 0, "stop": 2},
        "G-B": {"start": 2, "stop": 4},
        "G-C": {"start": 4, "stop": 6},
    }
    provenance = {
        "machine_frequency": {
            "schema_version": 1,
            "nominal_frequency_hz": 50.0,
            "machine_state_slices": layout,
        }
    }
    qualities = []
    for sample_time in time:
        qualities.append(AlgebraicNetworkSolution(
            bus_voltages={"B1": 1.0 + 0.0j},
            status="UNVERIFIED",
            accepted=True,
            quality_verified=False,
            solver_name="test-fixture",
            simulation_time=float(sample_time),
            study_provenance={
                "machine_base_mva": {"G-A": 100.0, "G-B": 200.0, "G-C": 50.0},
                "machine_inertia_constants": {"G-A": 4.0, "G-B": 2.0, "G-C": 3.0},
                "island_partition": {
                    "islands": (
                        {
                            "island_id": "island-A",
                            "bus_ids": ("BUS-1", "BUS-2"),
                            "topology_revision": 4,
                            "source_ids": ("G-A", "G-B"),
                            "solve_status": "ACCEPTED",
                        },
                        {
                            "island_id": "island-B",
                            "bus_ids": ("BUS-3",),
                            "topology_revision": 4,
                            "source_ids": ("G-C",),
                            "solve_status": "ACCEPTED",
                        },
                    )
                },
            },
        ))
    result = TransientStabilityResult(
        time=time,
        states=states,
        terminal_voltages=({"B1": 1.0 + 0.0j}, {"B1": 1.0 + 0.0j}),
        electrical_powers=({}, {}),
        provenance=provenance,
        algebraic_quality=tuple(qualities),
    )

    read_model = result.machine_frequency_read_model

    assert read_model.status == "AVAILABLE"
    assert read_model.coi_status == "AVAILABLE"
    assert read_model.base_convention == "H_i_times_machine_base_mva"
    assert read_model.island_samples[0] == {"island-A": 50.0, "island-B": 50.0}
    assert read_model.island_metadata[0]["island-A"]["bus_ids"] == ("BUS-1", "BUS-2")
    assert read_model.island_metadata[1]["island-A"]["topology_revision"] == 4
    assert read_model.island_samples[1] == {"island-A": 50.0, "island-B": 48.0}
    assert all(status == "AVAILABLE" for status in read_model.island_statuses[1].values())


def test_island_coi_fails_closed_when_machine_mva_base_is_missing():
    from core.solver.dynamics.dae_solver import AlgebraicNetworkSolution

    base = _result()
    quality = AlgebraicNetworkSolution(
        bus_voltages={"BUS-1": 1.0 + 0.0j},
        status="UNVERIFIED",
        accepted=True,
        quality_verified=False,
        solver_name="test-fixture",
        simulation_time=0.0,
        study_provenance={
            "machine_base_mva": {"G-A": 100.0},
            "machine_inertia_constants": {"G-A": 4.0, "G-B": 3.0},
            "island_partition": {
                "islands": (
                    {"island_id": "island-A", "bus_ids": ("BUS-1",), "topology_revision": 1, "source_ids": ("G-A",), "solve_status": "ACCEPTED"},
                    {"island_id": "island-B", "bus_ids": ("BUS-2",), "topology_revision": 1, "source_ids": ("G-B",), "solve_status": "ACCEPTED"},
                )
            },
        },
    )
    result = TransientStabilityResult(
        time=np.asarray([0.0]),
        states=base.states[:1],
        terminal_voltages=({},),
        electrical_powers=({},),
        provenance={
            "machine_frequency": {
                "nominal_frequency_hz": 50.0,
                "machine_state_slices": {
                    "G-A": {"start": 0, "stop": 2},
                    "G-B": {"start": 2, "stop": 4},
                },
            }
        },
        algebraic_quality=(quality,),
    )

    model = result.machine_frequency_read_model

    assert model.coi_status == "PARTIAL"
    assert model.island_samples[0] == {"island-A": 50.0}
    assert model.island_statuses[0]["island-B"] == "UNAVAILABLE_MISSING_MACHINE_MVA_BASE"


def test_dynamic_machine_association_round_trips_explicit_machine_mva_base():
    from core.analysis.dynamic_model_association import DynamicMachineModelAssociation
    from core.solver.dynamics.machine_models import ClassicalMachineParameters

    association = DynamicMachineModelAssociation(
        machine_id="G-BASE",
        bus_id="BUS-1",
        model_type="classical_synchronous_machine",
        parameters=ClassicalMachineParameters(H=4.0, Xd_prime=0.3),
        connection_path=("CB-1",),
        project_id="project-base",
        activation_generation=1,
        machine_base_mva=125.0,
    )

    restored = DynamicMachineModelAssociation.from_dict(association.to_dict())

    assert restored.machine_base_mva == 125.0
    assert restored.to_dict()["machine_base_mva"] == 125.0


def test_island_coi_is_unavailable_when_no_synchronous_machine_is_connected():
    from core.solver.dynamics.dae_solver import AlgebraicNetworkSolution

    quality = AlgebraicNetworkSolution(
        bus_voltages={"BUS-1": 0j},
        status="UNVERIFIED",
        accepted=True,
        quality_verified=False,
        solver_name="test-fixture",
        simulation_time=0.0,
        study_provenance={
            "machine_base_mva": {},
            "machine_inertia_constants": {},
            "island_partition": {
                "islands": (
                    {
                        "island_id": "island-empty",
                        "bus_ids": ("BUS-1",),
                        "topology_revision": 0,
                        "source_ids": (),
                        "solve_status": "ZERO_VOLTAGE_POLICY_APPLIED",
                    },
                )
            },
        },
    )
    result = TransientStabilityResult(
        time=np.asarray([0.0]),
        states=np.zeros((1, 2)),
        terminal_voltages=({},),
        electrical_powers=({},),
        provenance={
            "machine_frequency": {
                "nominal_frequency_hz": 50.0,
                "machine_state_slices": {"G-1": {"start": 0, "stop": 2}},
            }
        },
        algebraic_quality=(quality,),
    )

    model = result.machine_frequency_read_model

    assert model.coi_status == "UNAVAILABLE"
    assert model.island_samples[0] == {}
    assert model.island_statuses[0]["island-empty"] == "UNAVAILABLE_NO_CONNECTED_SYNCHRONOUS_MACHINE"


def test_dynamic_machine_association_without_base_remains_loadable_but_has_no_base():
    from core.analysis.dynamic_model_association import DynamicMachineModelAssociation
    from core.solver.dynamics.machine_models import ClassicalMachineParameters

    legacy = {
        "project_id": "project-legacy",
        "activation_generation": 1,
        "machine_id": "G-LEGACY",
        "bus_id": "BUS-1",
        "model_type": "classical_synchronous_machine",
        "connection_path": ["CB-1"],
        "parameters": {"H": 3.0, "Xd_prime": 0.3, "D": 0.0, "Efd": 1.0,
                       "initial_delta": 0.0, "initial_omega": 0.0},
    }

    restored = DynamicMachineModelAssociation.from_dict(legacy)

    assert restored.machine_base_mva is None
    assert restored.to_dict()["machine_base_mva"] is None
