"""Strict persistence codec for engineer-authored sampled-signal profiles."""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from copy import deepcopy
from typing import Any

from core.measurement.sampling_filter import SamplingFilterConfiguration

SAMPLING_FILTER_PROFILE_SCHEMA_VERSION = 1


class SamplingFilterProfileSerializationError(ValueError):
    """Invalid or non-canonical sampled-signal project configuration."""


def _finite(value: Any, path: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise SamplingFilterProfileSerializationError(f"{path} must be a finite number.")
    return float(value)


def serialize_sampling_filter_profiles(bindings: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    if not isinstance(bindings, Sequence) or isinstance(bindings, (str, bytes)):
        raise SamplingFilterProfileSerializationError("Sampling-filter bindings must be an array.")
    result = []
    channel_ids: set[str] = set()
    profile_configs: dict[str, dict[str, Any]] = {}
    for index, raw in enumerate(bindings):
        label = f"sampling_filter_profiles.bindings[{index}]"
        if not isinstance(raw, Mapping) or set(raw) != {"channel_id", "profile", "window_cycles", "nominal_frequency_hz"}:
            raise SamplingFilterProfileSerializationError(f"{label} has missing or unknown fields.")
        channel_id = raw["channel_id"]
        if not isinstance(channel_id, str) or not channel_id.strip():
            raise SamplingFilterProfileSerializationError(f"{label}.channel_id must be non-empty.")
        channel_id = channel_id.strip()
        if channel_id in channel_ids:
            raise SamplingFilterProfileSerializationError(f"Duplicate sampling-filter channel binding {channel_id!r}.")
        profile_data = raw["profile"]
        fields = {"profile_id", "sampling_frequency_hz", "cutoff_frequency_hz", "tap_count", "decimation_factor", "revision"}
        if not isinstance(profile_data, Mapping) or set(profile_data) != fields:
            raise SamplingFilterProfileSerializationError(f"{label}.profile has missing or unknown fields.")
        try:
            config = SamplingFilterConfiguration(**dict(profile_data))
        except (TypeError, ValueError, OverflowError) as exc:
            raise SamplingFilterProfileSerializationError(f"{label}.profile is invalid: {exc}") from exc
        cycles = _finite(raw["window_cycles"], f"{label}.window_cycles")
        nominal = _finite(raw["nominal_frequency_hz"], f"{label}.nominal_frequency_hz")
        if cycles <= 0.0 or nominal <= 0.0:
            raise SamplingFilterProfileSerializationError(f"{label} RMS cycles and nominal frequency must be positive.")
        output_rate = config.sampling_frequency_hz / config.decimation_factor
        count = cycles * output_rate / nominal
        if count < 1 or not math.isclose(count, round(count), rel_tol=0.0, abs_tol=1e-9):
            raise SamplingFilterProfileSerializationError(f"{label} RMS window must contain an integer number of output samples.")
        canonical = {
            "profile_id": config.profile_id,
            "sampling_frequency_hz": config.sampling_frequency_hz,
            "cutoff_frequency_hz": config.cutoff_frequency_hz,
            "tap_count": config.tap_count,
            "decimation_factor": config.decimation_factor,
            "revision": config.revision,
        }
        prior = profile_configs.get(config.profile_id)
        if prior is not None and prior != canonical:
            raise SamplingFilterProfileSerializationError(f"Conflicting configuration revisions for profile {config.profile_id!r}.")
        profile_configs[config.profile_id] = canonical
        channel_ids.add(channel_id)
        result.append({"channel_id": channel_id, "profile": canonical, "window_cycles": cycles, "nominal_frequency_hz": nominal})
    result.sort(key=lambda item: item["channel_id"])
    return {"schema": SAMPLING_FILTER_PROFILE_SCHEMA_VERSION, "bindings": result}


def deserialize_sampling_filter_profiles(data: Mapping[str, Any] | None) -> dict[str, Any]:
    if data is None:
        data = {"schema": SAMPLING_FILTER_PROFILE_SCHEMA_VERSION, "bindings": []}
    if not isinstance(data, Mapping) or set(data) != {"schema", "bindings"}:
        raise SamplingFilterProfileSerializationError("Sampling-filter inventory has non-canonical fields.")
    schema = data.get("schema")
    if isinstance(schema, bool) or not isinstance(schema, int) or schema != SAMPLING_FILTER_PROFILE_SCHEMA_VERSION:
        raise SamplingFilterProfileSerializationError("Unsupported sampling-filter inventory schema.")
    bindings = data.get("bindings")
    if not isinstance(bindings, list):
        raise SamplingFilterProfileSerializationError("Sampling-filter bindings must be an array.")
    return serialize_sampling_filter_profiles(deepcopy(bindings))


__all__ = ["SAMPLING_FILTER_PROFILE_SCHEMA_VERSION", "SamplingFilterProfileSerializationError", "serialize_sampling_filter_profiles", "deserialize_sampling_filter_profiles"]
