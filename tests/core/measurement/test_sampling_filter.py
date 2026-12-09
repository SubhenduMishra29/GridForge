from __future__ import annotations

import math
import pytest

from core.measurement.sampling_filter import (
    FilteredSample, RMSWindowProcessor, SampledValue, SamplingFilterConfiguration,
    SamplingFilterProcessor, SamplingProfileManager, design_windowed_sinc_lowpass,
)


def _config(**overrides):
    values = dict(profile_id="relay-current", sampling_frequency_hz=4000.0,
                  cutoff_frequency_hz=800.0, tap_count=31, decimation_factor=2)
    values.update(overrides)
    return SamplingFilterConfiguration(**values)


def test_fir_coefficients_have_unity_dc_gain_and_symmetric_phase() -> None:
    coefficients = design_windowed_sinc_lowpass(_config())
    assert sum(coefficients) == pytest.approx(1.0)
    assert coefficients == pytest.approx(tuple(reversed(coefficients)))


def test_profile_manager_requires_monotonic_revision() -> None:
    manager = SamplingProfileManager()
    first = manager.configure(_config())
    assert manager.require(first.profile_id) is first
    with pytest.raises(ValueError):
        manager.configure(_config(revision=1))
    second = manager.configure(_config(revision=2, cutoff_frequency_hz=700.0))
    assert manager.export_profiles() == (second,)


def test_fir_filters_before_decimation_and_reports_group_delay() -> None:
    config = _config()
    processor = SamplingFilterProcessor(config)
    samples = tuple(
        SampledValue(index / config.sampling_frequency_hz,
                     math.sin(2.0 * math.pi * 100.0 * index / config.sampling_frequency_hz))
        for index in range(200)
    )
    output = processor.process(samples)
    assert output
    assert all(item.profile_revision == 1 for item in output)
    assert all(item.group_delay_s == pytest.approx(15 / 4000.0) for item in output)
    assert all(item.timestamp_s < samples[-1].timestamp_s for item in output)


def test_rejects_cutoff_at_or_above_decimated_nyquist() -> None:
    with pytest.raises(ValueError):
        _config(cutoff_frequency_hz=1000.0)


def test_rejects_nonuniform_input_grid() -> None:
    processor = SamplingFilterProcessor(_config(decimation_factor=1))
    with pytest.raises(ValueError):
        processor.process((SampledValue(0.0, 1.0), SampledValue(0.001, 1.0),
                           SampledValue(0.003, 1.0)))


def test_rms_processor_uses_full_sliding_window() -> None:
    rms = RMSWindowProcessor(sampling_frequency_hz=1000.0, window_cycles=1.0,
                             nominal_frequency_hz=50.0)
    samples = tuple(FilteredSample(index / 1000.0, 2.0, 0.0, "p", 1)
                    for index in range(40))
    windows = rms.process(samples)
    assert len(windows) == 40 - 20 + 1
    assert all(item.rms == pytest.approx(2.0) for item in windows)
