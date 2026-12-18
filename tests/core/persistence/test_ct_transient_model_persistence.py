"""CT transient-model project persistence contract regressions."""

import pytest

from core.measurement.ct_saturation import CTExcitationPoint, CTTransientModel
from core.persistence.project_persistence import (
    ProjectPersistenceError,
    ProjectPersistenceService,
)


def _model(ct_id: str, *, revision: int = 1) -> CTTransientModel:
    return CTTransientModel(
        ct_id=ct_id,
        primary_to_secondary_ratio=100.0,
        total_secondary_resistance_ohm=1.25,
        total_secondary_inductance_h=0.002,
        initial_flux_linkage_vs=-0.015,
        revision=revision,
        excitation_curve=(
            CTExcitationPoint(0.0, 0.0),
            CTExcitationPoint(0.02, 0.1),
            CTExcitationPoint(0.05, 1.0),
        ),
    )


def test_ct_transient_model_persistence_round_trips_engineering_data():
    original = (_model("CT-B"), _model("CT-A", revision=3))

    payload = ProjectPersistenceService._serialize_ct_transient_models(original)
    restored = ProjectPersistenceService._deserialize_ct_transient_models(payload)

    assert tuple(item.ct_id for item in restored) == ("CT-A", "CT-B")
    assert restored == (_model("CT-A", revision=3), _model("CT-B"))
    assert restored[0].initial_flux_linkage_vs == pytest.approx(-0.015)
    assert restored[0].excitation_curve[-1] == CTExcitationPoint(0.05, 1.0)


def test_ct_transient_model_persistence_rejects_duplicate_ct_identity():
    with pytest.raises(ProjectPersistenceError, match="duplicate CT identities"):
        ProjectPersistenceService._serialize_ct_transient_models(
            (_model("CT-A"), _model("CT-A"))
        )


def test_ct_transient_model_persistence_rejects_unknown_model_fields():
    payload = ProjectPersistenceService._serialize_ct_transient_models((_model("CT-A"),))
    payload[0]["manufacturer_curve_label"] = "unmodeled"

    with pytest.raises(ProjectPersistenceError, match="unknown fields"):
        ProjectPersistenceService._deserialize_ct_transient_models(payload)


def test_ct_transient_model_persistence_rejects_non_monotonic_excitation_curve():
    payload = ProjectPersistenceService._serialize_ct_transient_models((_model("CT-A"),))
    payload[0]["excitation_curve"][2]["flux_linkage_vs"] = 0.02

    with pytest.raises(ProjectPersistenceError, match="Invalid persisted CT transient model"):
        ProjectPersistenceService._deserialize_ct_transient_models(payload)
