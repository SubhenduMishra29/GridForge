"""R3 project lifecycle integration tests."""

import pytest

from core.application.bootstrap import create_application
from core.application.revision_service import RevisionService
from core.application.project_presentation import ProjectPresentationCollection
from core.application.commands.sld_commands import SetSLDNodePositionCommand
from core.application.services.sld_service import SLDService
from core.model.bus import Bus
from core.network import Network
from core.persistence.project_persistence import ProjectPersistenceError, ProjectPersistenceService
from core.persistence.project_history import ProjectHistoryArchive
from ui.sld.sld_document import SLDDocument


def _network() -> Network:
    network = Network()
    network.add_bus(Bus("BUS-001", name="Bus 1", nominal_voltage_kv=132.0))
    network.add_bus(Bus("BUS-002", name="Bus 2", nominal_voltage_kv=33.0))
    return network


def _presentation(project_id: str = "PROJECT-001") -> SLDDocument:
    document = SLDDocument(document_id="SLD-001", name="Main SLD", project_id=project_id)
    document.model.create_node("SLD-NODE-001", "BUS-001", 100.0, 200.0)
    document.model.create_node("SLD-NODE-002", "BUS-002", 400.0, 300.0)
    return document


def _serializer(document: SLDDocument) -> dict:
    # Modified/dirty is transient lifecycle state, not canonical SLD data.
    return document.to_dict()


def _deserializer(data: dict) -> SLDDocument:
    return SLDDocument.from_dict(data)


def _serialize_collection(collection: ProjectPresentationCollection) -> dict:
    return {
        "schema": 1,
        "documents": [document.to_dict() for document in collection.documents],
        "active_document_id": collection.active_document_id,
    }


def _deserialize_collection(data: dict) -> ProjectPresentationCollection:
    documents = tuple(SLDDocument.from_dict(item) for item in data["documents"])
    return ProjectPresentationCollection.ordered(
        documents,
        data["active_document_id"],
    )


def _configure_collection_persistence(application, presentation: SLDDocument) -> None:
    lifecycle = application.project_lifecycle
    lifecycle.configure_presentation_collection_contract(
        serializer=_serialize_collection,
        deserializer=_deserialize_collection,
        activator=lambda _context, _collection: None,
    )
    lifecycle.configure_presentation_collection_snapshot_provider(
        lambda: ProjectPresentationCollection.single(presentation)
    )


def test_save_open_restores_sld_and_reopens_clean(tmp_path):
    application = create_application(_network())
    presentation = _presentation(application.project_lifecycle.context.project_id)
    application.attach_sld_service(SLDService(presentation))
    application.configure_project_presentation(
        presentation=presentation,
        serializer=_serializer,
        deserializer=_deserializer,
    )
    _configure_collection_persistence(application, presentation)

    path = tmp_path / "lifecycle.gridforge"
    application.save_project_as(str(path))
    assert application.is_dirty is False
    first_history = ProjectPersistenceService().load(path).project_history
    assert first_history is not None
    assert first_history.parent_revision_ids == ()
    first_archive = ProjectPersistenceService().load(path).project_history_archive
    assert first_archive is not None
    assert len(first_archive.revisions) == 1

    result = application.execute(SetSLDNodePositionCommand(node_id="SLD-NODE-001", x=777.0, y=888.0))
    assert result.success is True
    assert application.is_dirty is True

    application.save_project()
    assert application.is_dirty is False
    second_history = ProjectPersistenceService().load(path).project_history
    assert second_history is not None
    assert second_history.parent_revision_ids == (first_history.revision_id,)
    second_archive = ProjectPersistenceService().load(path).project_history_archive
    assert second_archive is not None
    assert len(second_archive.revisions) == 2

    merge_path = tmp_path / "merge-save-as.gridforge"
    application.save_project_as(
        str(merge_path),
        history_parent_revision_ids=(first_history.revision_id, second_history.revision_id),
    )
    merge_history = ProjectPersistenceService().load(merge_path).project_history
    assert merge_history is not None
    assert set(merge_history.parent_revision_ids) == {
        first_history.revision_id,
        second_history.revision_id,
    }
    application.close_project()
    assert application.project_lifecycle.has_project is False

    application.open_project(str(path))
    restored = application.presentation
    assert isinstance(restored, SLDDocument)
    assert restored.model.get_node("SLD-NODE-001").equipment_id == "BUS-001"
    assert restored.model.get_node("SLD-NODE-001").position == (777.0, 888.0)
    assert application.is_dirty is False


def test_failed_presentation_serialization_does_not_mark_project_clean(tmp_path):
    application = create_application(_network())
    presentation = _presentation(application.project_lifecycle.context.project_id)
    application.attach_sld_service(SLDService(presentation))
    application.configure_project_presentation(
        presentation=presentation,
        serializer=_serializer,
        deserializer=_deserializer,
    )
    _configure_collection_persistence(application, presentation)
    path = tmp_path / "lifecycle.gridforge"
    application.save_project_as(str(path))

    result = application.execute(SetSLDNodePositionCommand(node_id="SLD-NODE-001", x=901.0, y=902.0))
    assert result.success is True
    assert application.is_dirty is True

    def failing_serializer(_document: SLDDocument) -> dict:
        raise RuntimeError("serialization failure")

    application.project_lifecycle.configure_presentation_collection_contract(
        serializer=lambda _collection: failing_serializer(_document=presentation),
        deserializer=_deserialize_collection,
        activator=lambda _context, _collection: None,
    )
    with pytest.raises(RuntimeError, match="serialization failure"):
        application.save_project()
    assert application.is_dirty is True


def test_application_save_rejects_a_stale_persisted_revision_head(tmp_path):
    application = create_application(_network())
    presentation = _presentation(application.project_lifecycle.context.project_id)
    application.attach_sld_service(SLDService(presentation))
    application.configure_project_presentation(
        presentation=presentation,
        serializer=_serializer,
        deserializer=_deserializer,
    )
    _configure_collection_persistence(application, presentation)
    path = tmp_path / "stale-head.gridforge"
    application.save_project_as(str(path))

    # Simulate a second writer advancing the on-disk package after this
    # Application loaded/saved its current revision.
    context = application.project_lifecycle.context
    ProjectPersistenceService().save(
        context,
        application.project_lifecycle.network,
        path=path,
    )

    with pytest.raises(ProjectPersistenceError, match="history changed since it was loaded"):
        application.save_project()


def test_project_merge_revision_remains_dirty_until_successful_save():
    revisions = RevisionService()
    revisions.initialize_from_network(topology_revision=4)

    merged = revisions.initialize_after_project_merge(topology_revision=9)

    assert merged.model_revision == 1
    assert merged.topology_revision == 9
    assert merged.presentation_revision == 1
    assert revisions.is_dirty is True
    assert revisions.has_undo_transition is False
    assert revisions.has_redo_transition is False

    revisions.mark_persisted()

    assert revisions.is_dirty is False


def test_application_merge_preview_uses_exact_active_archive_revision_heads():
    application = create_application(_network())
    project_id = application.project_lifecycle.context.project_id

    def snapshot(name: str, equipment_id: str | None = None) -> dict:
        elements = []
        if equipment_id is not None:
            elements.append({
                "type": "BUS",
                "id": equipment_id,
                "state": {"nominal_voltage_kv": 33.0},
            })
        return {
            "schema": 12,
            "project": {"project_id": project_id, "name": name},
            "network": {
                "schema": 1,
                "elements": elements,
                "connectivity": {
                    "schema": 1,
                    "junctions": [],
                    "simple_wires": [],
                },
            },
            "presentations": {"documents": []},
        }

    archive = ProjectHistoryArchive.create_root(snapshot("Ancestor"))
    root_id = archive.head_revision_id
    archive = archive.append(snapshot("Baseline", "BUS-BASE"), (root_id,))
    baseline_id = archive.head_revision_id
    archive = archive.append(snapshot("Incoming", "BUS-IN"), (root_id,))
    incoming_id = archive.head_revision_id
    application.project_lifecycle._project_history_archive = archive

    records = application.project_merge_revision_records
    preview = application.preview_project_merge(baseline_id, incoming_id)

    assert {record.revision_id for record in records} == {
        baseline_id, incoming_id
    }
    assert root_id not in {record.revision_id for record in records}
    assert preview.baseline_revision_id == baseline_id
    assert preview.incoming_revision_id == incoming_id
    with pytest.raises(ValueError, match="current branch tips"):
        application.preview_project_merge(root_id, incoming_id)
    assert preview.merge_base_revision_id == root_id
    assert preview.comparison.ready
    assert {
        item["id"] for item in preview.comparison.candidate["network"]["elements"]
    } == {"BUS-BASE", "BUS-IN"}
