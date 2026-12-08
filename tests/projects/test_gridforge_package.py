"""Canonical project-persistence regression tests."""

import json

import pytest

from core.application.project import ProjectContext
from core.model.bus import Bus
from core.model.transformer import Transformer
from core.network.network import Network
from core.persistence.project_persistence import ProjectPersistenceError, ProjectPersistenceService
from core.persistence.migration import AmbiguousElectricalDataError, LegacyElectricalDataMigration
from core.persistence.project_history import ProjectHistoryArchive
from core.application.project_merge import ProjectMergeComparison
from core.application.project_merge_validation import ProjectMergeCandidateValidator
from core.application.project_merge_history import ProjectMergeRevisionGraph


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


def test_project_package_persists_full_revision_snapshots_and_branch_heads(tmp_path):
    service = ProjectPersistenceService()
    network = Network()
    path = tmp_path / "history-branches.gridforge"

    root_context = ProjectContext("PROJECT-BRANCHES", "Root", None)
    service.save(root_context, network, path=path)
    root_loaded = service.load(path)
    root_archive = root_loaded.project_history_archive

    assert isinstance(root_archive, ProjectHistoryArchive)
    assert len(root_archive.revisions) == 1
    root_revision_id = root_archive.head_revision_id

    baseline_context = ProjectContext("PROJECT-BRANCHES", "Baseline branch", None)
    baseline_archive = service.save(
        baseline_context,
        network,
        path=path,
        project_history=root_loaded.project_history,
        project_history_archive=root_archive,
        history_parent_revision_ids=(root_revision_id,),
    )
    baseline_revision_id = baseline_archive.head_revision_id

    incoming_context = ProjectContext("PROJECT-BRANCHES", "Incoming branch", None)
    incoming_archive = service.save(
        incoming_context,
        network,
        path=path,
        project_history=baseline_archive.head,
        project_history_archive=baseline_archive,
        history_parent_revision_ids=(root_revision_id,),
    )
    incoming_revision_id = incoming_archive.head_revision_id

    merge_context = ProjectContext("PROJECT-BRANCHES", "Merged branch", None)
    merged_archive = service.save(
        merge_context,
        network,
        path=path,
        project_history=incoming_archive.head,
        project_history_archive=incoming_archive,
        history_parent_revision_ids=(baseline_revision_id, incoming_revision_id),
    )
    restored = service.load(path).project_history_archive

    assert restored is not None
    assert restored.head_revision_id == merged_archive.head_revision_id
    assert {item.record.revision_id for item in restored.revisions} == {
        root_revision_id,
        baseline_revision_id,
        incoming_revision_id,
        merged_archive.head_revision_id,
    }
    assert set(restored.head.parent_revision_ids) == {baseline_revision_id, incoming_revision_id}
    assert restored.snapshot_for(baseline_revision_id)["project"]["name"] == "Baseline branch"


def test_resolved_merge_candidate_passes_detached_persistence_and_core_validation(tmp_path):
    service = ProjectPersistenceService()
    path = tmp_path / "merge-validation.gridforge"
    context = ProjectContext("PROJECT-MERGE-VALIDATION", "Merge Validation", None)
    service.save(context, Network(), path=path)
    archive = service.load(path).project_history_archive
    assert archive is not None
    canonical_snapshot = archive.snapshot_for(archive.head_revision_id)

    root_revision_id = archive.head_revision_id
    baseline_archive = archive.append(canonical_snapshot, (root_revision_id,))
    baseline_revision_id = baseline_archive.head_revision_id
    branch_archive = baseline_archive.append(canonical_snapshot, (root_revision_id,))
    incoming_revision_id = branch_archive.head_revision_id
    graph = ProjectMergeRevisionGraph.from_archive(branch_archive)
    head_preview = graph.compare_heads(baseline_revision_id, incoming_revision_id)
    assert head_preview.comparison.ready
    resolved = ProjectMergeComparison.resolve(head_preview.comparison, ())
    validated = ProjectMergeCandidateValidator.validate(resolved)

    assert validated.project_id == context.project_id
    assert validated.snapshot["schema"] == resolved.schema_version
    assert validated.network.validate()
    with pytest.raises(TypeError):
        validated.snapshot["project"]["name"] = "Mutated"
