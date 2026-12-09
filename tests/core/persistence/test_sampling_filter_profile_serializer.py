from __future__ import annotations

import pytest

from core.persistence.sampling_filter_profile_serializer import (
    SamplingFilterProfileSerializationError, deserialize_sampling_filter_profiles,
    serialize_sampling_filter_profiles,
)


def _binding(channel="CH-A", profile_id="relay-A"):
    return {"channel_id": channel, "profile": {
        "profile_id": profile_id, "sampling_frequency_hz": 4000.0,
        "cutoff_frequency_hz": 800.0, "tap_count": 31,
        "decimation_factor": 2, "revision": 3,
    }, "window_cycles": 1.0, "nominal_frequency_hz": 50.0}


def test_sampling_filter_inventory_round_trip():
    expected = {"schema": 1, "bindings": [_binding()]}
    assert serialize_sampling_filter_profiles([_binding()]) == expected
    assert deserialize_sampling_filter_profiles(expected) == expected


def test_sampling_filter_inventory_rejects_duplicate_channel():
    with pytest.raises(SamplingFilterProfileSerializationError, match="Duplicate sampling-filter channel"):
        serialize_sampling_filter_profiles([_binding(), _binding(profile_id="relay-B")])


def test_sampling_filter_inventory_rejects_conflicting_profile_revision():
    other = _binding("CH-B")
    other["profile"]["revision"] = 4
    with pytest.raises(SamplingFilterProfileSerializationError, match="Conflicting configuration revisions"):
        serialize_sampling_filter_profiles([_binding(), other])


def test_sampling_filter_inventory_rejects_invalid_rms_window():
    invalid = _binding()
    invalid["window_cycles"] = 0.5
    with pytest.raises(SamplingFilterProfileSerializationError, match="integer number"):
        serialize_sampling_filter_profiles([invalid])
