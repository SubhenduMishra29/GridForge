from uuid import uuid4

import pytest

from core.application.ct_commissioning import (
    CTCommissioningEvidence,
    CTCommissioningEvidenceManager,
)
from core.persistence.project_persistence import (
    ProjectPersistenceError,
    ProjectPersistenceService,
)


def evidence(**overrides):
    values = {
        "evidence_id": str(uuid4()),
        "project_id": "project-a",
        "ct_id": "CT-01",
        "test_type": "ratio",
        "observed_value": 100.0,
        "unit": "A/A",
        "acceptance_criteria": "100:1 ± 0.5%",
        "instrument_id": "TEST-SET-01",
        "calibration_reference": "CAL-2026-001",
        "performed_at": "2026-12-18T09:00:00+05:30",
        "operator_id": "operator-1",
    }
    values.update(overrides)
    return CTCommissioningEvidence(**values)


def test_ct_commissioning_evidence_round_trips_strictly():
    record = evidence()
    restored = CTCommissioningEvidence.from_dict(record.to_dict())
    assert restored == record
    with pytest.raises(ValueError, match="Unknown"):
        CTCommissioningEvidence.from_dict({**record.to_dict(), "unrecognized": True})


def test_reviewed_disposition_requires_reviewer_and_timestamp():
    with pytest.raises(ValueError, match="reviewer_id"):
        evidence(status="accepted")
    reviewed = evidence(status="accepted", reviewer_id="reviewer-1",
                        reviewed_at="2026-12-18T10:00:00+05:30")
    assert reviewed.status == "accepted"


def test_evidence_manager_compare_and_swap_rejects_stale_snapshot():
    manager = CTCommissioningEvidenceManager()
    first = evidence()
    assert manager.restore_records(expected_current=(), replacement=(first,)) == (first,)
    with pytest.raises(RuntimeError, match="changed"):
        manager.restore_records(expected_current=(), replacement=())


def test_project_persistence_codec_enforces_project_and_duplicate_identity():
    record = evidence()
    encoded = [record.to_dict()]
    assert ProjectPersistenceService._deserialize_ct_commissioning_evidence(
        encoded, "project-a"
    ) == (record,)
    with pytest.raises(ProjectPersistenceError, match="different project"):
        ProjectPersistenceService._deserialize_ct_commissioning_evidence(encoded, "project-b")
    with pytest.raises(ProjectPersistenceError, match="duplicate"):
        ProjectPersistenceService._deserialize_ct_commissioning_evidence(
            [record.to_dict(), record.to_dict()], "project-a"
        )
