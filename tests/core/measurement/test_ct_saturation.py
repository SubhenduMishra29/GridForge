from __future__ import annotations

import math
import pytest

from core.measurement.ct_saturation import (
    CTExcitationPoint,
    CTPrimarySample,
    CTTransientModel,
    CTTransientModelEngine,
    CTTransientModelManager,
)


def _model(revision: int = 1, initial_flux: float = 0.0) -> CTTransientModel:
    return CTTransientModel(
        ct_id="CT-1",
        primary_to_secondary_ratio=100.0,
        total_secondary_resistance_ohm=1.0,
        total_secondary_inductance_h=0.0,
        excitation_curve=(
            CTExcitationPoint(0.0, 0.0),
            CTExcitationPoint(0.01, 0.01),
            CTExcitationPoint(0.02, 0.5),
            CTExcitationPoint(0.04, 5.0),
        ),
        initial_flux_linkage_vs=initial_flux,
        revision=revision,
    )


def test_excitation_curve_requires_origin_and_strict_monotonicity() -> None:
    with pytest.raises(ValueError):
        CTTransientModel(
            ct_id="CT-1",
            primary_to_secondary_ratio=100,
            total_secondary_resistance_ohm=1,
            total_secondary_inductance_h=0,
            excitation_curve=(CTExcitationPoint(0.01, 0.1), CTExcitationPoint(0.02, 0.2)),
        )


def test_manager_owns_engineer_configured_models_and_revisions() -> None:
    manager = CTTransientModelManager()
    first = manager.configure(_model())
    assert manager.get("CT-1") is first
    second = manager.configure(_model(revision=2, initial_flux=0.005))
    assert second.revision == 2
    assert manager.export_models() == (second,)
    assert manager.remove("CT-1") is second


def test_transient_engine_returns_finite_saturated_secondary_waveform() -> None:
    result = CTTransientModelEngine.simulate(
        _model(),
        (
            CTPrimarySample(0.0, 0.0),
            CTPrimarySample(0.001, 100.0),
            CTPrimarySample(0.002, 100.0),
            CTPrimarySample(0.003, 0.0),
        ),
    )
    assert result.ct_id == "CT-1"
    assert result.model_revision == 1
    assert len(result.samples) == 4
    assert all(math.isfinite(sample.secondary_current_a) for sample in result.samples)
    assert any(
        not math.isclose(sample.secondary_current_a, sample.ideal_secondary_current_a)
        for sample in result.samples[1:]
    )


def test_engine_rejects_non_monotonic_time_samples() -> None:
    with pytest.raises(ValueError):
        CTTransientModelEngine.simulate(
            _model(),
            (CTPrimarySample(0.0, 1.0), CTPrimarySample(0.0, 2.0)),
        )
