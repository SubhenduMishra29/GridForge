from __future__ import annotations

import pytest

from core.application.project import ProjectContext
from core.application.services.measurement_channel_service import MeasurementChannelService
from core.network.network import Network


def _context(project_id: str) -> ProjectContext:
    return ProjectContext(project_id=project_id, name=project_id, path=None)


def test_active_measurement_registry_requires_positive_integer_generation():
    service = MeasurementChannelService()
    network = Network()

    for generation in (0, -1, True, 1.5, "2"):
        with pytest.raises(ValueError):
            service.activate(_context("project-invalid"), network, (), generation=generation)

    assert service.project_id is None
    assert service.network is None
    assert service.channels == {}


def test_failed_candidate_measurement_activation_preserves_live_registry():
    service = MeasurementChannelService()
    first_context = _context("project-first")
    first_network = Network()
    service.activate(first_context, first_network, (), generation=3)
    before = service.snapshot_state()

    with pytest.raises(ValueError):
        service.activate(
            _context("project-candidate"),
            Network(),
            ({"channel_id": "incomplete-definition"},),
            generation=4,
        )

    after = service.snapshot_state()
    assert after[0] is before[0]
    assert after[1] == before[1]
    assert after[2] == before[2]
    assert after[3] is before[3]
    assert after[4] is before[4]


def test_measurement_activation_rollback_restores_exact_previous_registry():
    service = MeasurementChannelService()
    first_context = _context("project-first")
    first_network = Network()
    service.activate(first_context, first_network, (), generation=7)
    before = service.snapshot_state()

    rollback = service.activate(
        _context("project-second"),
        Network(),
        (),
        generation=8,
    )
    assert service.project_id == "project-second"
    assert service.activation_generation == 8

    rollback()
    after = service.snapshot_state()
    assert after[0] is before[0]
    assert after[1] == before[1]
    assert after[2] == before[2]
    assert after[3] is before[3]
    assert after[4] is before[4]

    # Compensation is intentionally safe to repeat.
    rollback()
    assert service.snapshot_state()[4] is before[4]
