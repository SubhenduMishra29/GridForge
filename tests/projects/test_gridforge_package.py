"""Canonical project-persistence regression tests."""

import json

import pytest

from core.application.project import ProjectContext
from core.model.bus import Bus
from core.model.transformer import Transformer
from core.network.network import Network
from core.persistence.project_persistence import ProjectPersistenceError, ProjectPersistenceService
from core.persistence.migration import AmbiguousElectricalDataError, LegacyElectricalDataMigration


def test_project_round_trip_preserves_transformer_basis_and_identity(tmp_path):
    network = Network()
    from_bus = Bus("BUS-1", name="HV", nominal_voltage_kv=132.0)
    to_bus = Bus("BUS-2", name="LV", nominal_voltage_kv=33.0)
    transformer = Transformer(
        "TR-1",
        endpoint_from=from_bus,
        endpoint_to=to_bus,
        r=0.01,
        x=0.08,
        b=0.002,
        impedance_basis="pu",
        impedance_base_mva=50.0,
        impedance_base_voltage_kv=132.0,
        rate_mva=50.0,
    )
    network.add_bus(from_bus)
    network.add_bus(to_bus)
    network.add_transformer(transformer)

    service = ProjectPersistenceService()
    context = ProjectContext("PROJECT-001", "Transformer Persistence", None)
    path = tmp_path / "project.gridforge"
    service.save(context, network, path=path)

    restored = service.load(path)
    restored_transformer = restored.network.get_by_id("transformer", "TR-1")

    assert restored.context.project_id == "PROJECT-001"
    assert restored.context.name == "Transformer Persistence"
    assert restored.network.get_by_id("bus", "BUS-1").name == "HV"
    assert restored_transformer.id == "TR-1"
    assert restored_transformer.impedance_basis == "pu"
    assert restored_transformer.impedance_base_mva == 50.0
    assert restored_transformer.impedance_base_voltage_kv == 132.0
    assert restored_transformer.r == 0.01
    assert restored_transformer.x == 0.08
    assert restored_transformer.b == 0.002
    assert {t.endpoint.id for t in restored_transformer.terminals if t.endpoint is not None} == {"BUS-1", "BUS-2"}


def test_legacy_transformer_without_explicit_basis_is_rejected():
    try:
        LegacyElectricalDataMigration().migrate(
            "transformer",
            {"r": 0.01, "x": 0.08, "b": 0.0},
        )
    except AmbiguousElectricalDataError:
        return
    raise AssertionError("Ambiguous legacy transformer impedance must not be inferred.")


def test_project_history_is_persisted_and_each_save_advances_ancestry(tmp_path):
    service = ProjectPersistenceService()
    context = ProjectContext("PROJECT-HISTORY", "History", None)
    path = tmp_path / "history.gridforge"
    network = Network()

    service.save(context, network, path=path)
    first = service.load(path).project_history

    assert first is not None
    assert first.project_id == context.project_id
    assert first.parent_revision_ids == ()

    service.save(context, network, path=path, project_history=first)
    second = service.load(path).project_history

    assert second is not None
    assert second.revision_id != first.revision_id
    assert second.parent_revision_ids == (first.revision_id,)

    with pytest.raises(ProjectPersistenceError, match="history changed since it was loaded"):
        service.save(context, network, path=path, project_history=first)


def test_project_history_detects_project_json_tampering_on_load(tmp_path):
    service = ProjectPersistenceService()
    context = ProjectContext("PROJECT-HISTORY-TAMPER", "History integrity", None)
    path = tmp_path / "history-tamper.gridforge"
    service.save(context, Network(), path=path)

    project_path = path / "project.json"
    project = json.loads(project_path.read_text(encoding="utf-8"))
    project["project"]["name"] = "Modified without revision"
    project_path.write_text(json.dumps(project), encoding="utf-8")

    with pytest.raises(ProjectPersistenceError, match="snapshot digest"):
        service.load(path)
