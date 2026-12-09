from __future__ import annotations

import math
import pytest

from core.application.services.sampled_signal_conditioning_service import (
    SampledSignalConditioningService,
)
from core.measurement.sampling_filter import SampledValue, SamplingFilterConfiguration


def _profile():
    return SamplingFilterConfiguration(
        profile_id="relay-A-phase",
        sampling_frequency_hz=4000.0,
        cutoff_frequency_hz=800.0,
        tap_count=31,
        decimation_factor=2,
    )


def test_application_pipeline_requires_active_project_and_channel_profile():
    service = SampledSignalConditioningService()
    with pytest.raises(RuntimeError, match="No active project"):
        service.process(channel_id="CH-A", samples=())
    service.activate_project("P-01")
    with pytest.raises(KeyError, match="No sampled-signal conditioning profile"):
        service.process(channel_id="CH-A", samples=())


def test_application_pipeline_filters_and_produces_relay_rms_windows():
    service = SampledSignalConditioningService()
    service.activate_project("P-01")
    service.configure_channel(
        channel_id="CH-A", profile=_profile(),
        window_cycles=1.0, nominal_frequency_hz=50.0,
    )
    fs = 4000.0
    samples = tuple(
        SampledValue(index / fs, 10.0 * math.sin(2.0 * math.pi * 50.0 * index / fs))
        for index in range(800)
    )
    result = service.process(channel_id="CH-A", samples=samples)
    assert result.project_id == "P-01"
    assert result.profile_revision == 1
    assert result.filtered_samples
    assert result.rms_windows
    assert all(window.sample_count == 40 for window in result.rms_windows)


def test_project_deactivation_discards_channel_filter_state():
    service = SampledSignalConditioningService()
    service.activate_project("P-01")
    service.configure_channel(
        channel_id="CH-A", profile=_profile(),
        window_cycles=1.0, nominal_frequency_hz=50.0,
    )
    service.deactivate_project()
    assert service.project_id is None
    service.activate_project("P-02")
    with pytest.raises(KeyError):
        service.process(channel_id="CH-A", samples=())



def test_project_configuration_round_trip_restores_fresh_processor_state():
    service = SampledSignalConditioningService()
    service.activate_project("P-01")
    service.configure_channel(
        channel_id="CH-A", profile=_profile(),
        window_cycles=1.0, nominal_frequency_hz=50.0,
    )
    persisted = service.snapshot_project_configuration()
    service.deactivate_project()
    service.activate_project("P-02")
    service.restore_project_configuration(persisted)
    assert service.snapshot_project_configuration() == persisted
    result = service.process(
        channel_id="CH-A",
        samples=(SampledValue(0.0, 1.0),),
    )
    assert result.filtered_samples == ()
    assert result.rms_windows == ()



def test_shared_profile_is_retained_until_last_channel_binding_is_removed():
    service = SampledSignalConditioningService()
    service.activate_project("P-01")
    service.configure_channel(
        channel_id="CH-A", profile=_profile(),
        window_cycles=1.0, nominal_frequency_hz=50.0,
    )
    service.configure_channel(
        channel_id="CH-B", profile=_profile(),
        window_cycles=1.0, nominal_frequency_hz=50.0,
    )
    assert service.channels_for_profile("relay-A") == ("CH-A", "CH-B")
    service.remove_channel("CH-A")
    assert service.profiles.require("relay-A") == _profile()
    service.remove_channel("CH-B")
    with pytest.raises(KeyError, match="not configured"):
        service.profiles.require("relay-A")


def test_project_activation_rollback_restores_previous_profile_configuration():
    service = SampledSignalConditioningService()
    service.activate_project("P-01")
    service.configure_channel(
        channel_id="CH-A", profile=_profile(),
        window_cycles=1.0, nominal_frequency_hz=50.0,
    )
    previous = service.snapshot_state()
    service.activate_project("P-02")
    service.configure_channel(
        channel_id="CH-B",
        profile=SamplingFilterConfiguration(
            profile_id="relay-B", sampling_frequency_hz=4000.0,
            cutoff_frequency_hz=800.0, tap_count=31,
            decimation_factor=2, revision=1,
        ),
        window_cycles=1.0, nominal_frequency_hz=50.0,
    )
    service.restore_state(previous)
    assert service.project_id == "P-01"
    assert service.snapshot_project_configuration()[0]["channel_id"] == "CH-A"
