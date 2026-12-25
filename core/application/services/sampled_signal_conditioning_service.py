"""Application orchestration for configured sampled measurement conditioning.

This service owns per-project filter/RMS state. It does not mutate logical
MeasurementChannels or manufacture trusted source attestations. The returned
RMS windows are immutable inputs for the caller's normal, authenticated
measurement-publication / protection-snapshot path.
"""
from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from typing import Iterable, Mapping, Any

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
    activation_generation: int
    filtered_samples: tuple[FilteredSample, ...]
    rms_windows: tuple[RMSWindow, ...]


@dataclass(slots=True)
class _ChannelPipeline:
    profile: SamplingFilterConfiguration
    filter_processor: SamplingFilterProcessor
    rms_processor: RMSWindowProcessor
    window_cycles: float
    nominal_frequency_hz: float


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
        self._activation_generation = 0
        self._pipelines: dict[str, _ChannelPipeline] = {}
        self._lock = RLock()

    @property
    def project_id(self) -> str | None:
        with self._lock:
            return self._project_id

    @property
    def profiles(self) -> SamplingProfileManager:
        return self._profiles

    @property
    def activation_generation(self) -> int:
        with self._lock:
            return self._activation_generation

    def activate_project(self, project_id: str, *, activation_generation: int = 1) -> None:
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("project_id must be a non-empty stable identity.")
        if isinstance(activation_generation, bool) or not isinstance(activation_generation, int) or activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        with self._lock:
            self._project_id = project_id.strip()
            self._activation_generation = activation_generation
            self._pipelines.clear()
            self._profiles.clear()

    def deactivate_project(self) -> None:
        with self._lock:
            self._project_id = None
            self._activation_generation = 0
            self._pipelines.clear()
            self._profiles.clear()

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
        if not isinstance(profile, SamplingFilterConfiguration):
            raise TypeError("profile must be a SamplingFilterConfiguration.")

        with self._lock:
            if self._project_id is None:
                raise RuntimeError("No active project; sampled-signal profiles cannot be configured.")

            def build_pipeline(configuration, cycles, nominal):
                output_frequency = configuration.sampling_frequency_hz / configuration.decimation_factor
                return _ChannelPipeline(
                    profile=configuration,
                    filter_processor=SamplingFilterProcessor(configuration),
                    rms_processor=RMSWindowProcessor(
                        sampling_frequency_hz=output_frequency,
                        window_cycles=cycles,
                        nominal_frequency_hz=nominal,
                    ),
                    window_cycles=float(cycles),
                    nominal_frequency_hz=float(nominal),
                )

            channel_key = channel_id.strip()
            previous = self._pipelines.get(channel_key)
            try:
                registered = self._profiles.require(profile.profile_id)
            except KeyError:
                registered = None

            # A profile revision is shared by every channel bound to that profile.
            # Rebuild all affected pipelines together so no channel continues to
            # report an old revision while the profile registry reports a new one.
            if registered is not None and registered != profile:
                candidates = {
                    key: build_pipeline(profile, item.window_cycles, item.nominal_frequency_hz)
                    for key, item in self._pipelines.items()
                    if item.profile.profile_id == profile.profile_id
                }
                candidates[channel_key] = build_pipeline(profile, window_cycles, nominal_frequency_hz)
                configured = self._profiles.configure(profile)
                self._pipelines.update(candidates)
            else:
                candidate = build_pipeline(profile, window_cycles, nominal_frequency_hz)
                configured = registered or self._profiles.configure(profile)
                self._pipelines[channel_key] = _ChannelPipeline(
                    profile=configured,
                    filter_processor=candidate.filter_processor,
                    rms_processor=candidate.rms_processor,
                    window_cycles=candidate.window_cycles,
                    nominal_frequency_hz=candidate.nominal_frequency_hz,
                )

            if previous is not None and previous.profile.profile_id != configured.profile_id:
                if not any(
                    item.profile.profile_id == previous.profile.profile_id
                    for item in self._pipelines.values()
                ):
                    self._profiles.remove(previous.profile.profile_id)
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
                activation_generation=self._activation_generation,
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

    def snapshot_state(self) -> tuple[Any, ...]:
        """Capture exact project and processor ownership for lifecycle rollback."""
        with self._lock:
            return self._project_id, self._activation_generation, dict(self._pipelines), self._profiles.export_profiles()

    def restore_state(self, state: tuple[Any, ...]) -> None:
        if not isinstance(state, tuple) or len(state) != 4:
            raise TypeError("sampled-signal conditioning state is invalid.")
        project_id, activation_generation, pipelines, profiles = state
        if project_id is not None and (not isinstance(project_id, str) or not project_id.strip()):
            raise ValueError("sampled-signal state project identity is invalid.")
        if isinstance(activation_generation, bool) or not isinstance(activation_generation, int) or activation_generation < 0:
            raise ValueError("sampled-signal state activation generation is invalid.")
        if not isinstance(pipelines, dict):
            raise TypeError("sampled-signal state pipelines must be a mapping.")
        with self._lock:
            self._profiles.replace_all(profiles)
            self._project_id = project_id
            self._activation_generation = activation_generation
            self._pipelines = dict(pipelines)

    def binding_for_channel(self, channel_id: str) -> dict[str, Any]:
        if not isinstance(channel_id, str) or not channel_id.strip():
            raise ValueError("channel_id must be a non-empty stable identity.")
        with self._lock:
            try:
                item = self._pipelines[channel_id.strip()]
            except KeyError as exc:
                raise KeyError(f"No sampling-filter profile is bound to channel {channel_id!r}.") from exc
            return {
                "channel_id": channel_id.strip(),
                "profile": item.profile,
                "window_cycles": item.window_cycles,
                "nominal_frequency_hz": item.nominal_frequency_hz,
            }

    def remove_channel(self, channel_id: str) -> None:
        if not isinstance(channel_id, str) or not channel_id.strip():
            raise ValueError("channel_id must be a non-empty stable identity.")
        with self._lock:
            if self._project_id is None:
                raise RuntimeError("No active project; sampled-signal profiles cannot be removed.")
            try:
                removed = self._pipelines.pop(channel_id.strip())
            except KeyError as exc:
                raise KeyError(f"No sampling-filter profile is bound to channel {channel_id!r}.") from exc
            if not any(item.profile.profile_id == removed.profile.profile_id for item in self._pipelines.values()):
                self._profiles.remove(removed.profile.profile_id)

    def channels_for_profile(self, profile_id: str) -> tuple[str, ...]:
        with self._lock:
            return tuple(sorted(
                channel_id for channel_id, item in self._pipelines.items()
                if item.profile.profile_id == profile_id
            ))

    def snapshot_profiles(self) -> tuple[SamplingFilterConfiguration, ...]:
        return self._profiles.export_profiles()

    def snapshot_project_configuration(self) -> tuple[dict[str, Any], ...]:
        """Return durable engineer configuration; session filter/RMS history is excluded."""
        with self._lock:
            return tuple({
                "channel_id": channel_id,
                "profile": {
                    "profile_id": item.profile.profile_id,
                    "sampling_frequency_hz": item.profile.sampling_frequency_hz,
                    "cutoff_frequency_hz": item.profile.cutoff_frequency_hz,
                    "tap_count": item.profile.tap_count,
                    "decimation_factor": item.profile.decimation_factor,
                    "revision": item.profile.revision,
                },
                "window_cycles": item.window_cycles,
                "nominal_frequency_hz": item.nominal_frequency_hz,
            } for channel_id, item in sorted(self._pipelines.items()))

    def restore_project_configuration(self, bindings: Iterable[Mapping[str, Any]]) -> None:
        """Restore project profiles into fresh processors with empty transient state."""
        pipelines: dict[str, _ChannelPipeline] = {}
        profiles: dict[str, SamplingFilterConfiguration] = {}
        for raw in bindings:
            if not isinstance(raw, Mapping) or not isinstance(raw.get("profile"), Mapping):
                raise TypeError("sampling-filter binding/profile must be mappings.")
            profile = SamplingFilterConfiguration(**dict(raw["profile"]))
            channel_id = raw.get("channel_id")
            if not isinstance(channel_id, str) or not channel_id.strip():
                raise ValueError("channel_id must be a non-empty stable identity.")
            channel_id = channel_id.strip()
            if channel_id in pipelines:
                raise ValueError(f"Duplicate sampling-filter channel binding {channel_id!r}.")
            cycles, nominal = float(raw["window_cycles"]), float(raw["nominal_frequency_hz"])
            output_rate = profile.sampling_frequency_hz / profile.decimation_factor
            pipelines[channel_id] = _ChannelPipeline(
                profile=profile,
                filter_processor=SamplingFilterProcessor(profile),
                rms_processor=RMSWindowProcessor(
                    sampling_frequency_hz=output_rate,
                    window_cycles=cycles,
                    nominal_frequency_hz=nominal,
                ),
                window_cycles=cycles,
                nominal_frequency_hz=nominal,
            )
            prior = profiles.get(profile.profile_id)
            if prior is not None and prior != profile:
                raise ValueError(f"Conflicting persisted revisions for profile {profile.profile_id!r}.")
            profiles[profile.profile_id] = profile
        with self._lock:
            if self._project_id is None:
                raise RuntimeError("Activate a project before restoring sampled-signal configuration.")
            self._profiles.replace_all(profiles.values())
            self._pipelines = pipelines


__all__ = ["ConditionedSignalResult", "SampledSignalConditioningService"]
