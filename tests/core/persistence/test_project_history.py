"""Regression coverage for canonical persisted project history metadata."""

import copy
from types import MappingProxyType

import pytest

from core.persistence.project_history import (
    ProjectHistoryRecord,
    ProjectHistoryArchive,
    project_snapshot_digest,
)


def _project():
    return {
        "schema": 11,
        "project": {"project_id": "PROJECT-1", "name": "Test project"},
        "network": {
            "schema": 1,
            "elements": [
                {"type": "BUS", "id": "BUS-1", "state": {"voltage_kv": 11.0}}
            ],
        },
    }


def test_history_record_round_trips_and_verifies_canonical_snapshot():
    project = _project()
    record = ProjectHistoryRecord.create(project)
    persisted = copy.deepcopy(project)
    persisted["history"] = record.to_dict()

    restored = ProjectHistoryRecord.from_dict(persisted["history"])
    restored.verify_snapshot(persisted)

    assert restored == record
    assert restored.snapshot_sha256 == project_snapshot_digest(project)
    assert len(restored.revision_id) == 64


def test_history_revision_identity_includes_parent_revision_ids():
    project = _project()
    root = ProjectHistoryRecord.create(project)
    child_a = ProjectHistoryRecord.create(project, (root.revision_id,))
    child_b = ProjectHistoryRecord.create(project, ("different-parent",))

    assert child_a.revision_id != root.revision_id
    assert child_a.revision_id != child_b.revision_id
    assert child_a.parent_revision_ids == (root.revision_id,)


def test_history_digest_is_independent_of_json_object_key_order():
    first = _project()
    second = {
        "network": first["network"],
        "project": first["project"],
        "schema": first["schema"],
    }

    assert project_snapshot_digest(first) == project_snapshot_digest(second)


def test_history_rejects_tampered_project_snapshot_and_record():
    project = _project()
    record = ProjectHistoryRecord.create(project)
    tampered = copy.deepcopy(project)
    tampered["network"]["elements"][0]["state"]["voltage_kv"] = 33.0

    with pytest.raises(ValueError, match="snapshot digest"):
        record.verify_snapshot(tampered)

    bad_record = record.to_dict()
    bad_record["revision_id"] = "0" * 64
    with pytest.raises(ValueError, match="revision_id"):
        ProjectHistoryRecord.from_dict(bad_record).verify_snapshot(project)


def test_history_rejects_invalid_parent_lists_and_unknown_fields():
    record = ProjectHistoryRecord.create(_project())
    payload = record.to_dict()
    payload["parent_revision_ids"] = "not-an-array"

    with pytest.raises(TypeError, match="must be an array"):
        ProjectHistoryRecord.from_dict(payload)

    payload = record.to_dict()
    payload["unexpected"] = True
    with pytest.raises(ValueError, match="fields must be exactly"):
        ProjectHistoryRecord.from_dict(payload)


def test_history_rejects_non_finite_and_non_json_project_values():
    project = _project()
    project["network"]["bad_value"] = float("nan")
    with pytest.raises(ValueError, match="canonical JSON"):
        project_snapshot_digest(project)

    project = _project()
    project["network"]["bad_value"] = object()
    with pytest.raises(ValueError, match="canonical JSON"):
        project_snapshot_digest(project)


def test_history_rejects_duplicate_and_self_parent_ids():
    project = _project()
    with pytest.raises(ValueError, match="repeat a parent"):
        ProjectHistoryRecord.create(project, ("parent", "parent"))

    with pytest.raises(ValueError, match="own parent"):
        ProjectHistoryRecord(
            project_id="PROJECT-1",
            revision_id="same",
            parent_revision_ids=("same",),
            snapshot_sha256="0" * 64,
        )


def test_history_digest_rejects_non_string_object_keys():
    project = _project()
    project["network"][7] = "invalid-key"

    with pytest.raises(ValueError, match="non-string object key"):
        project_snapshot_digest(project)


def test_history_digest_accepts_recursively_immutable_mapping_snapshots():
    project = _project()
    immutable = MappingProxyType({
        "schema": project["schema"],
        "project": MappingProxyType(project["project"]),
        "network": MappingProxyType({
            "schema": 1,
            "elements": (
                MappingProxyType({
                    "type": "BUS",
                    "id": "BUS-1",
                    "state": MappingProxyType({"voltage_kv": 11.0}),
                }),
            ),
        }),
    })

    assert project_snapshot_digest(immutable) == project_snapshot_digest(project)


def test_history_rejects_noncanonical_whitespace_in_parent_revision_ids():
    with pytest.raises(ValueError, match="canonical non-empty strings"):
        ProjectHistoryRecord.create(_project(), (" parent ",))


def test_history_archive_round_trips_complete_revision_ancestry():
    root_payload = _project()
    root = ProjectHistoryArchive.create_root(root_payload)

    child_payload = copy.deepcopy(root_payload)
    child_payload["project"]["name"] = "Child revision"
    child = root.append(child_payload)

    archive = ProjectHistoryArchive.from_dict(child.to_dict())

    assert archive.head.revision_id == child.head.revision_id
    assert archive.head.parent_revision_ids == (root.head.revision_id,)
    assert dict(archive.snapshot_for(root.head.revision_id)["project"]) == root_payload["project"]
    assert len(archive.revisions) == 2


def test_history_archive_retains_two_branch_heads_for_later_merge():
    root = ProjectHistoryArchive.create_root(_project())

    baseline_payload = _project()
    baseline_payload["project"]["name"] = "Baseline branch"
    baseline = root.append(baseline_payload, (root.head_revision_id,))

    incoming_payload = _project()
    incoming_payload["project"]["name"] = "Incoming branch"
    incoming = baseline.append(incoming_payload, (root.head_revision_id,))

    restored = ProjectHistoryArchive.from_dict(incoming.to_dict())

    assert {item.record.revision_id for item in restored.revisions} == {
        root.head_revision_id,
        baseline.head_revision_id,
        incoming.head_revision_id,
    }
    assert restored.head.parent_revision_ids == (root.head_revision_id,)


def test_history_archive_rejects_missing_parent_and_snapshot_tampering():
    root = ProjectHistoryArchive.create_root(_project())
    payload = root.to_dict()
    payload["revisions"][0]["snapshot"]["project"]["name"] = "Tampered"

    with pytest.raises(ValueError, match="snapshot digest"):
        ProjectHistoryArchive.from_dict(payload)

    child_payload = _project()
    child_payload["project"]["name"] = "Child"
    child = root.append(child_payload)
    payload = child.to_dict()
    payload["revisions"][1]["record"]["parent_revision_ids"] = ["missing"]

    with pytest.raises(ValueError, match="missing parents"):
        ProjectHistoryArchive.from_dict(payload)
