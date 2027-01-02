"""Explicit sampled-signal conditioning for acquisition and protection studies.

This is a discrete-time, pre-decimation FIR model. It cannot undo aliasing
already introduced by a hardware ADC or an under-resolved solver time step.
The producer must supply a uniform input grid at the declared input rate.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import math
from threading import RLock
from typing import Iterable


def _finite(value: float, name: str) -> float:
    if isinstance(value, bool):
        raise TypeError(f"{name} must be finite.")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be finite.") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite.")
    return result


@dataclass(frozen=True, slots=True)
class SamplingFilterConfiguration:
    profile_id: str
    sampling_frequency_hz: float
    cutoff_frequency_hz: float
    tap_count: int = 63
    decimation_factor: int = 1
    revision: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.profile_id, str) or not self.profile_id.strip():
            raise ValueError("profile_id must be a non-empty string.")
        object.__setattr__(self, "profile_id", self.profile_id.strip())
        fs = _finite(self.sampling_frequency_hz, "sampling_frequency_hz")
        cutoff = _finite(self.cutoff_frequency_hz, "cutoff_frequency_hz")
        if fs <= 0.0 or cutoff <= 0.0:
            raise ValueError("Sampling and cutoff frequencies must be positive.")
        if isinstance(self.tap_count, bool) or not isinstance(self.tap_count, int) or self.tap_count < 3 or self.tap_count % 2 == 0:
            raise ValueError("tap_count must be an odd integer >= 3.")
        if isinstance(self.decimation_factor, bool) or not isinstance(self.decimation_factor, int) or self.decimation_factor < 1:
            raise ValueError("decimation_factor must be a positive integer.")
        output_nyquist = fs / (2.0 * self.decimation_factor)
        if cutoff >= output_nyquist:
            raise ValueError("cutoff_frequency_hz must be below the post-decimation Nyquist frequency.")
        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or self.revision < 1:
            raise ValueError("revision must be a positive integer.")
        object.__setattr__(self, "sampling_frequency_hz", fs)
        object.__setattr__(self, "cutoff_frequency_hz", cutoff)


@dataclass(frozen=True, slots=True)
class SampledValue:
    timestamp_s: float
    value: float


@dataclass(frozen=True, slots=True)
class FilteredSample:
    timestamp_s: float
    value: float
    group_delay_s: float
    profile_id: str
    profile_revision: int


@dataclass(frozen=True, slots=True)
class RMSWindow:
    timestamp_s: float
    rms: float
    sample_count: int
    window_duration_s: float


def design_windowed_sinc_lowpass(configuration: SamplingFilterConfiguration) -> tuple[float, ...]:
    """Design a unity-DC-gain linear-phase FIR using a Blackman window."""
    if not isinstance(configuration, SamplingFilterConfiguration):
        raise TypeError("configuration must be SamplingFilterConfiguration.")
    count = configuration.tap_count
    midpoint = (count - 1) / 2.0
    normalized_cutoff = configuration.cutoff_frequency_hz / configuration.sampling_frequency_hz
    coefficients: list[float] = []
    for index in range(count):
        offset = index - midpoint
        ideal = 2.0 * normalized_cutoff if offset == 0 else (
            math.sin(2.0 * math.pi * normalized_cutoff * offset) / (math.pi * offset)
        )
        window = 0.42 - 0.5 * math.cos(2.0 * math.pi * index / (count - 1)) + 0.08 * math.cos(
            4.0 * math.pi * index / (count - 1)
        )
        coefficients.append(ideal * window)
    total = sum(coefficients)
    if not math.isfinite(total) or abs(total) < 1.0e-15:
        raise ArithmeticError("FIR coefficient normalization failed.")
    return tuple(value / total for value in coefficients)


class SamplingFilterProcessor:
    """Stateful FIR processor; filtering occurs before any configured decimation."""

    def __init__(self, configuration: SamplingFilterConfiguration) -> None:
        self.configuration = configuration
        self.coefficients = design_windowed_sinc_lowpass(configuration)
        self._history: deque[float] = deque(maxlen=configuration.tap_count)
        self._first_timestamp: float | None = None
        self._last_timestamp: float | None = None
        self._input_count = 0
        self._lock = RLock()

    @property
    def group_delay_s(self) -> float:
        return ((self.configuration.tap_count - 1) / 2.0) / self.configuration.sampling_frequency_hz

    @property
    def initialized(self) -> bool:
        with self._lock:
            return len(self._history) == self.configuration.tap_count

    def reset(self) -> None:
        with self._lock:
            self._history.clear()
            self._first_timestamp = None
            self._last_timestamp = None
            self._input_count = 0

    def process(self, samples: Iterable[SampledValue]) -> tuple[FilteredSample, ...]:
        batch = tuple(samples)
        if any(not isinstance(item, SampledValue) for item in batch):
            raise TypeError("process requires SampledValue records.")
        output: list[FilteredSample] = []
        expected_dt = 1.0 / self.configuration.sampling_frequency_hz
        tolerance = max(1.0e-9, expected_dt * 1.0e-5)
        with self._lock:
            # Validate the entire incoming frame before advancing streaming state.
            validated: list[tuple[float, float]] = []
            previous_timestamp = self._last_timestamp
            for item in batch:
                timestamp = _finite(item.timestamp_s, "timestamp_s")
                value = _finite(item.value, "sample value")
                if previous_timestamp is not None:
                    actual_dt = timestamp - previous_timestamp
                    if actual_dt <= 0.0 or abs(actual_dt - expected_dt) > tolerance:
                        raise ValueError("Input samples must be strictly increasing on the configured uniform time grid.")
                previous_timestamp = timestamp
                validated.append((timestamp, value))

            candidate_history = deque(self._history, maxlen=self.configuration.tap_count)
            candidate_first_timestamp = self._first_timestamp
            candidate_input_count = self._input_count
            for timestamp, value in validated:
                if candidate_first_timestamp is None:
                    candidate_first_timestamp = timestamp
                candidate_history.append(value)
                current_index = candidate_input_count
                candidate_input_count += 1
                if len(candidate_history) < self.configuration.tap_count:
                    continue
                if current_index % self.configuration.decimation_factor:
                    continue
                filtered = sum(coefficient * sample for coefficient, sample in zip(
                    self.coefficients, reversed(candidate_history)
                ))
                if not math.isfinite(filtered):
                    raise ArithmeticError("FIR filter produced a non-finite output.")
                output.append(FilteredSample(
                    timestamp_s=timestamp - self.group_delay_s,
                    value=filtered,
                    group_delay_s=self.group_delay_s,
                    profile_id=self.configuration.profile_id,
                    profile_revision=self.configuration.revision,
                ))
            self._history = candidate_history
            self._first_timestamp = candidate_first_timestamp
            self._last_timestamp = previous_timestamp
            self._input_count = candidate_input_count
        return tuple(output)


class SamplingProfileManager:
    """Thread-safe configuration manager; engineer supplies each profile's data."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._profiles: dict[str, SamplingFilterConfiguration] = {}

    def configure(self, configuration: SamplingFilterConfiguration) -> SamplingFilterConfiguration:
        if not isinstance(configuration, SamplingFilterConfiguration):
            raise TypeError("configuration must be SamplingFilterConfiguration.")
        with self._lock:
            current = self._profiles.get(configuration.profile_id)
            expected = 1 if current is None else current.revision + 1
            if configuration.revision != expected:
                raise ValueError(f"Profile {configuration.profile_id!r} revision must be {expected}.")
            self._profiles[configuration.profile_id] = configuration
            return configuration

    def require(self, profile_id: str) -> SamplingFilterConfiguration:
        with self._lock:
            try:
                return self._profiles[profile_id]
            except KeyError as exc:
                raise KeyError(f"Sampling profile {profile_id!r} is not configured.") from exc

    def remove(self, profile_id: str) -> SamplingFilterConfiguration:
        with self._lock:
            try:
                return self._profiles.pop(profile_id)
            except KeyError as exc:
                raise KeyError(f"Sampling profile {profile_id!r} is not configured.") from exc

    def replace_all(self, configurations: Iterable[SamplingFilterConfiguration]) -> None:
        candidates = {}
        for configuration in configurations:
            if not isinstance(configuration, SamplingFilterConfiguration):
                raise TypeError("all restored profiles must be SamplingFilterConfiguration values.")
            if configuration.profile_id in candidates:
                raise ValueError(f"Duplicate restored sampling profile {configuration.profile_id!r}.")
            candidates[configuration.profile_id] = configuration
        with self._lock:
            self._profiles = candidates

    def clear(self) -> None:
        with self._lock:
            self._profiles.clear()

    def export_profiles(self) -> tuple[SamplingFilterConfiguration, ...]:
        with self._lock:
            return tuple(self._profiles[key] for key in sorted(self._profiles))


class RMSWindowProcessor:
    """True sliding-window RMS over filtered samples on a uniform output grid."""

    def __init__(self, *, sampling_frequency_hz: float, window_cycles: float, nominal_frequency_hz: float) -> None:
        fs = _finite(sampling_frequency_hz, "sampling_frequency_hz")
        cycles = _finite(window_cycles, "window_cycles")
        nominal = _finite(nominal_frequency_hz, "nominal_frequency_hz")
        if fs <= 0.0 or cycles <= 0.0 or nominal <= 0.0:
            raise ValueError("Sampling frequency, window cycles and nominal frequency must be positive.")
        exact_count = cycles * fs / nominal
        count = round(exact_count)
        if count < 1 or not math.isclose(exact_count, count, rel_tol=0.0, abs_tol=1.0e-9):
            raise ValueError("RMS window must contain an integer number of samples.")
        self.sampling_frequency_hz = fs
        self.window_cycles = cycles
        self.nominal_frequency_hz = nominal
        self._values: deque[float] = deque(maxlen=count)
        self._last_timestamp: float | None = None
        self._lock = RLock()

    @property
    def sample_count(self) -> int:
        return self._values.maxlen or 0

    def reset(self) -> None:
        with self._lock:
            self._values.clear()
            self._last_timestamp = None

    def process(self, samples: Iterable[FilteredSample]) -> tuple[RMSWindow, ...]:
        batch = tuple(samples)
        if any(not isinstance(item, FilteredSample) for item in batch):
            raise TypeError("RMS processor requires FilteredSample records.")
        output: list[RMSWindow] = []
        dt = 1.0 / self.sampling_frequency_hz
        tolerance = max(1.0e-9, dt * 1.0e-5)
        with self._lock:
            validated: list[tuple[float, float]] = []
            previous_timestamp = self._last_timestamp
            for item in batch:
                timestamp = _finite(item.timestamp_s, "timestamp_s")
                value = _finite(item.value, "filtered sample")
                if previous_timestamp is not None:
                    actual = timestamp - previous_timestamp
                    if actual <= 0.0 or abs(actual - dt) > tolerance:
                        raise ValueError("RMS input samples must follow the configured uniform output grid.")
                previous_timestamp = timestamp
                validated.append((timestamp, value))
            candidate_values = deque(self._values, maxlen=self.sample_count)
            for timestamp, value in validated:
                candidate_values.append(value)
                if len(candidate_values) == self.sample_count:
                    # Scaled sum-of-squares avoids intermediate overflow for
                    # large but finite engineering samples.
                    scale = max(abs(item) for item in candidate_values)
                    rms = (
                        0.0 if scale == 0.0
                        else scale * math.sqrt(
                            sum((item / scale) ** 2 for item in candidate_values)
                            / self.sample_count
                        )
                    )
                    if not math.isfinite(rms):
                        raise ArithmeticError("RMS processor produced a non-finite result.")
                    output.append(RMSWindow(
                        timestamp_s=timestamp,
                        rms=rms,
                        sample_count=self.sample_count,
                        window_duration_s=(self.sample_count - 1) / self.sampling_frequency_hz,
                    ))
            self._values = candidate_values
            self._last_timestamp = previous_timestamp
        return tuple(output)


__all__ = [
    "SamplingFilterConfiguration", "SampledValue", "FilteredSample", "RMSWindow",
    "design_windowed_sinc_lowpass", "SamplingFilterProcessor", "SamplingProfileManager",
    "RMSWindowProcessor",
]
