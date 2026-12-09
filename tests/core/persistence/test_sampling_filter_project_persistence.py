from __future__ import annotations

import pytest

from core.application.project import ProjectContext
from core.model.bus import Bus
from core.network import Network
from core.persistence.project_persistence import ProjectPersistenceError, ProjectPersistenceService


def _network():
    network = Network()
    network.add_bus(Bus("BUS-001", name="Bus 1", nominal_voltage_kv=132.0))
    network.rebuild_topology()
    return network


def _binding(channel="CH-A"):
    return {"channel_id": channel, "profile": {
        "profile_id": "relay-A", "sampling_frequency_hz": 4000.0,
        "cutoff_frequency_hz": 800.0, "tap_count": 31,
        "decimation_factor": 2, "revision": 2,
    }, "window_cycles": 1.0, "nominal_frequency_hz": 50.0}


def test_sampling_filter_project_round_trip(tmp_path):
    service = ProjectPersistenceService()
    context = ProjectContext("PROJECT-SAMPLING", "Sampling persistence", None)
    path = tmp_path / "sampling.gridforge"
    service.save(context, _network(), None, path,
        measurement_definitions=({"channel_id": "CH-A"},),
        sampling_filter_profiles=(_binding(),))
    assert service.load(path).sampling_filter_profiles == (_binding(),)


def test_sampling_filter_project_rejects_missing_channel(tmp_path):
    service = ProjectPersistenceService()
    context = ProjectContext("PROJECT-SAMPLING", "Sampling persistence", None)
    with pytest.raises(ProjectPersistenceError, match="missing MeasurementChannel"):
        service.save(context, _network(), None, tmp_path / "bad.gridforge",
            measurement_definitions=({"channel_id": "CH-OTHER"},),
            sampling_filter_profiles=(_binding(),))
