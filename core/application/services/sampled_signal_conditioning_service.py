"""Application orchestration for configured sampled measurement conditioning.

This service owns per-project filter/RMS state. It does not mutate logical
MeasurementChannels or manufacture trusted source attestations. The returned
RMS windows are immutable inputs for the caller's normal, authenticated
measurement-publication / protection-snapshot path.
"""
from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from typing import Iterable

from core.measurement.sampling_filter import (
    FilteredSample,
    RMSWindow,
    RMSWindowProcessor,
    SampledValue,
    SamplingFilterConfiguration,
    SamplingFilterProcessor,
    SamplingProfileManager,
)


@dataclass(frozen=True, slots=True)
class ConditionedSignalResult:
    project_id: str
    channel_id: str
    profile_id: str
    profile_revision: int
    filtered_samples: tuple[FilteredSample, ...]
    rms_windows: tuple[RMSWindow, ...]


@dataclass(slots=True)
class _ChannelPipeline:
    profile: SamplingFilterConfiguration
    filter_processor: SamplingFilterProcessor
    rms_processor: RMSWindowProcessor


class SampledSignalConditioningService:
    """Project-scoped FIR and relay-window orchestration at the Application boundary.

    A caller must provide the producer's original uniformly sampled waveform.
    If the producer grid is already aliased, this service cannot reconstruct
    the lost spectrum. RMS windows are returned for authenticated publication
    through MeasurementChannelService; no trust envelope is synthesized here.
    """

    def __init__(self, profiles: SamplingProfileManager | None = None) -> None:
        self._profiles = profiles or SamplingProfileManager()
        self._project_id: str | None = None
        self._pipelines: dict[str, _ChannelPipeline] = {}
        self._lock = RLock()

    @property
    def project_id(self) -> str | None:
        with self._lock:
            return self._project_id

    @property
    def profiles(self) -> SamplingProfileManager:
        return self._profiles

    def activate_project(self, project_id: str) -> None:
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("project_id must be a non-empty stable identity.")
        with self._lock:
            self._project_id = project_id.strip()
            self._pipelines.clear()

    def deactivate_project(self) -> None:
        with self._lock:
            self._project_id = None
            self._pipelines.clear()

    def configure_channel(
        self,
        *,
        channel_id: str,
        profile: SamplingFilterConfiguration,
        window_cycles: float,
        nominal_frequency_hz: float,
    ) -> SamplingFilterConfiguration:
        if not isinstance(channel_id, str) or not channel_id.strip():
            raise ValueError("channel_id must be a non-empty stable identity.")
        with self._lock:
            if self._project_id is None:
                raise RuntimeError("No active project; sampled-signal profiles cannot be configured.")
            # Build the full candidate pipeline before mutating the profile registry.
            output_frequency = (
                profile.sampling_frequency_hz / profile.decimation_factor
            )
            pipeline = _ChannelPipeline(
                profile=profile,
                filter_processor=SamplingFilterProcessor(profile),
                rms_processor=RMSWindowProcessor(
                    sampling_frequency_hz=output_frequency,
                    window_cycles=window_cycles,
                    nominal_frequency_hz=nominal_frequency_hz,
                ),
            )
            configured = self._profiles.configure(profile)
            self._pipelines[channel_id.strip()] = _ChannelPipeline(
                profile=configured,
                filter_processor=pipeline.filter_processor,
                rms_processor=pipeline.rms_processor,
            )
            return configured

    def process(
        self, *, channel_id: str, samples: Iterable[SampledValue]
    ) -> ConditionedSignalResult:
        if not isinstance(channel_id, str) or not channel_id.strip():
            raise ValueError("channel_id must be a non-empty stable identity.")
        batch = tuple(samples)
        with self._lock:
            if self._project_id is None:
                raise RuntimeError("No active project; sampled-signal processing is unavailable.")
            project_id = self._project_id
            try:
                pipeline = self._pipelines[channel_id.strip()]
            except KeyError as exc:
                raise KeyError(
                    f"No sampled-signal conditioning profile is configured for channel {channel_id!r}."
                ) from exc
            filtered = pipeline.filter_processor.process(batch)
            rms = pipeline.rms_processor.process(filtered)
            return ConditionedSignalResult(
                project_id=project_id,
                channel_id=channel_id.strip(),
                profile_id=pipeline.profile.profile_id,
                profile_revision=pipeline.profile.revision,
                filtered_samples=filtered,
                rms_windows=rms,
            )

    def reset_channel(self, channel_id: str) -> None:
        with self._lock:
            try:
                pipeline = self._pipelines[channel_id.strip()]
            except KeyError as exc:
                raise KeyError(f"No sampled-signal pipeline for channel {channel_id!r}.") from exc
            pipeline.filter_processor.reset()
            pipeline.rms_processor.reset()

    def snapshot_profiles(self) -> tuple[SamplingFilterConfiguration, ...]:
        return self._profiles.export_profiles()


__all__ = ["ConditionedSignalResult", "SampledSignalConditioningService"]
