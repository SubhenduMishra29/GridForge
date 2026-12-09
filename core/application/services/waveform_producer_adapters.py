"""Source-specific trust/contract adapters for sampled waveform conditioning.

These adapters do not infer CT/PT ratios, per-unit bases, branch terminals,
or solver resampling. Producers must supply samples already expressed in the
MeasurementChannel engineering unit on the declared uniform input grid.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import math
from types import MappingProxyType
from typing import Any, Callable, Mapping, Protocol, runtime_checkable
from threading import RLock

from core.application.services.measurement_channel_service import MeasurementSampleAttestation
from core.measurement.measurement_channel import MeasurementQuality
from core.measurement.sampling_filter import SampledValue
from .sampled_signal_conditioning_service import (
    ConditionedSignalResult, SampledSignalConditioningService,
)


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, (tuple, list)):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(_freeze(item) for item in value)
    return value


class WaveformSourceKind(Enum):
    SOLVER = "SOLVER"
    HARDWARE = "HARDWARE"


def waveform_payload_digest(
    *, project_id: str, activation_generation: int, channel_id: str,
    producer_id: str, quantity_id: str, unit: str, timestamp_domain: str,
    samples: tuple[SampledValue, ...], acquisition_frame_id: str | None,
) -> str:
    payload = {
        "project_id": project_id,
        "activation_generation": activation_generation,
        "channel_id": channel_id,
        "producer_id": producer_id,
        "quantity_id": quantity_id,
        "unit": unit,
        "timestamp_domain": timestamp_domain,
        "acquisition_frame_id": acquisition_frame_id,
        "samples": [[float(item.timestamp_s), float(item.value)] for item in samples],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


@runtime_checkable
class WaveformAcquisitionAdapter(Protocol):
    """Hardware/DAQ adapter contract for one authenticated waveform frame."""

    @property
    def adapter_id(self) -> str: ...

    def acquire_waveform(self, profile: Any) -> "SampledWaveformBatch":
        """Return a complete timestamped frame and its signed frame envelope."""
        ...


@dataclass(frozen=True, slots=True)
class SampledWaveformBatch:
    source_kind: WaveformSourceKind
    project_id: str
    activation_generation: int
    channel_id: str
    producer_id: str
    quantity_id: str
    unit: str
    timestamp_domain: str
    samples: tuple[SampledValue, ...]
    provenance: Mapping[str, Any]
    attestation: MeasurementSampleAttestation | None = None
    acquisition_frame_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.source_kind, WaveformSourceKind):
            raise TypeError("source_kind must be WaveformSourceKind.")
        for name in ("project_id", "channel_id", "producer_id", "quantity_id", "unit", "timestamp_domain"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                raise ValueError(f"{name} must be a canonical non-empty string.")
        if isinstance(self.activation_generation, bool) or not isinstance(self.activation_generation, int) or self.activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        samples = tuple(self.samples)
        if not samples or any(not isinstance(item, SampledValue) for item in samples):
            raise ValueError("A waveform batch requires non-empty SampledValue records.")
        previous = None
        for index, sample in enumerate(samples):
            timestamp, value = sample.timestamp_s, sample.value
            if isinstance(timestamp, bool) or not isinstance(timestamp, (int, float)) or not math.isfinite(timestamp):
                raise ValueError(f"Waveform timestamp {index} must be finite.")
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"Waveform value {index} must be finite.")
            if previous is not None and timestamp <= previous:
                raise ValueError("Waveform timestamps must be strictly increasing.")
            previous = timestamp
        if not isinstance(self.provenance, Mapping):
            raise TypeError("waveform provenance must be a mapping.")
        if self.acquisition_frame_id is not None and (
            not isinstance(self.acquisition_frame_id, str)
            or not self.acquisition_frame_id.strip()
            or self.acquisition_frame_id != self.acquisition_frame_id.strip()
        ):
            raise ValueError("acquisition_frame_id must be None or a canonical non-empty string.")
        if self.source_kind is WaveformSourceKind.SOLVER and self.attestation is not None:
            raise ValueError("Solver waveform batches use solver provenance, not hardware attestations.")
        if self.source_kind is WaveformSourceKind.HARDWARE:
            if not isinstance(self.attestation, MeasurementSampleAttestation):
                raise TypeError("Hardware waveform batches require a trusted MeasurementSampleAttestation.")
            if not self.acquisition_frame_id:
                raise ValueError("Hardware waveform batches require an acquisition_frame_id.")
        object.__setattr__(self, "samples", samples)
        object.__setattr__(self, "provenance", _freeze(self.provenance))


@dataclass(frozen=True, slots=True)
class WaveformConditioningResult:
    source_kind: WaveformSourceKind
    channel_id: str
    producer_id: str
    quantity_id: str
    unit: str
    source_provenance: Mapping[str, Any]
    payload_digest: str
    conditioned: ConditionedSignalResult

    def __post_init__(self) -> None:
        if not isinstance(self.conditioned, ConditionedSignalResult):
            raise TypeError("conditioned must be ConditionedSignalResult.")
        object.__setattr__(self, "source_provenance", _freeze(self.source_provenance))


class _WaveformProducerAdapter:
    def __init__(
        self, conditioning: SampledSignalConditioningService,
        channel_resolver: Callable[[str], Any],
    ) -> None:
        if not isinstance(conditioning, SampledSignalConditioningService):
            raise TypeError("conditioning must be SampledSignalConditioningService.")
        if not callable(channel_resolver):
            raise TypeError("channel_resolver must be callable.")
        self._conditioning = conditioning
        self._channel_resolver = channel_resolver

    def _validate_common(self, batch: SampledWaveformBatch) -> Any:
        if not isinstance(batch, SampledWaveformBatch):
            raise TypeError("batch must be SampledWaveformBatch.")
        if batch.project_id != self._conditioning.project_id:
            raise PermissionError("Waveform batch belongs to a different active project.")
        if batch.activation_generation != self._conditioning.activation_generation:
            raise PermissionError("Waveform batch belongs to a stale project activation.")
        channel = self._channel_resolver(batch.channel_id)
        if getattr(channel, "unit", None) != batch.unit:
            raise ValueError("Waveform unit does not match the target MeasurementChannel engineering unit.")
        if getattr(channel, "timestamp_domain", None) != batch.timestamp_domain:
            raise ValueError("Waveform timestamp domain does not match the configured MeasurementChannel domain.")
        if getattr(channel, "producer_id", None) != batch.producer_id:
            raise PermissionError("Waveform producer identity does not match the configured MeasurementChannel producer.")
        binding = self._conditioning.binding_for_channel(batch.channel_id)
        expected_rate = binding["profile"].sampling_frequency_hz
        if len(batch.samples) > 1:
            expected = 1.0 / expected_rate
            tolerance = max(1.0e-9, expected * 1.0e-5)
            for index, (left, right) in enumerate(zip(batch.samples, batch.samples[1:])):
                interval = right.timestamp_s - left.timestamp_s
                if abs(interval - expected) > tolerance:
                    raise ValueError(
                        f"Waveform sample interval at index {index} does not match the configured input sampling frequency."
                    )
        return channel

    def _condition(self, batch: SampledWaveformBatch) -> WaveformConditioningResult:
        digest = waveform_payload_digest(
            project_id=batch.project_id,
            activation_generation=batch.activation_generation,
            channel_id=batch.channel_id,
            producer_id=batch.producer_id,
            quantity_id=batch.quantity_id,
            unit=batch.unit,
            timestamp_domain=batch.timestamp_domain,
            samples=batch.samples,
            acquisition_frame_id=batch.acquisition_frame_id,
        )
        conditioned = self._conditioning.process(channel_id=batch.channel_id, samples=batch.samples)
        return WaveformConditioningResult(
            source_kind=batch.source_kind,
            channel_id=batch.channel_id,
            producer_id=batch.producer_id,
            quantity_id=batch.quantity_id,
            unit=batch.unit,
            source_provenance=batch.provenance,
            payload_digest=digest,
            conditioned=conditioned,
        )


class SolverWaveformProducerAdapter(_WaveformProducerAdapter):
    """Condition solver-provided traces after explicit channel/unit mapping."""

    def condition(self, batch: SampledWaveformBatch) -> WaveformConditioningResult:
        if not isinstance(batch, SampledWaveformBatch) or batch.source_kind is not WaveformSourceKind.SOLVER:
            raise TypeError("SolverWaveformProducerAdapter requires a SOLVER waveform batch.")
        self._validate_common(batch)
        required = {"study_id", "study_revision", "solver_id", "source_equipment_id"}
        if not required.issubset(batch.provenance):
            raise ValueError("Solver waveform provenance must identify study, revision, solver and source equipment.")
        revision = batch.provenance["study_revision"]
        if isinstance(revision, bool) or not isinstance(revision, int) or revision < 1:
            raise ValueError("Solver study_revision must be a positive integer.")
        return self._condition(batch)


class HardwareWaveformProducerAdapter(_WaveformProducerAdapter):
    """Condition a hardware frame only after authenticating its complete payload digest."""

    def __init__(
        self, conditioning: SampledSignalConditioningService,
        channel_resolver: Callable[[str], Any], *,
        attestation_verifier: Callable[[MeasurementSampleAttestation, Any, str], bool] | None,
    ) -> None:
        super().__init__(conditioning, channel_resolver)
        if attestation_verifier is not None and not callable(attestation_verifier):
            raise TypeError("attestation_verifier must be callable or None.")
        self._attestation_verifier = attestation_verifier
        self._sequence_lock = RLock()
        self._last_frame_by_channel: dict[tuple[str, int, str], tuple[int, float]] = {}

    def condition(self, batch: SampledWaveformBatch) -> WaveformConditioningResult:
        if not isinstance(batch, SampledWaveformBatch) or batch.source_kind is not WaveformSourceKind.HARDWARE:
            raise TypeError("HardwareWaveformProducerAdapter requires a HARDWARE waveform batch.")
        channel = self._validate_common(batch)
        attestation = batch.attestation
        if not batch.acquisition_frame_id:
            raise PermissionError("Hardware waveform frame requires a stable acquisition_frame_id.")
        if attestation is None:
            raise PermissionError("Hardware waveform frame has no trusted attestation.")
        if self._attestation_verifier is None:
            raise PermissionError("A waveform-frame signature verifier is not configured.")
        digest = waveform_payload_digest(
            project_id=batch.project_id,
            activation_generation=batch.activation_generation,
            channel_id=batch.channel_id,
            producer_id=batch.producer_id,
            quantity_id=batch.quantity_id,
            unit=batch.unit,
            timestamp_domain=batch.timestamp_domain,
            samples=batch.samples,
            acquisition_frame_id=batch.acquisition_frame_id,
        )
        if (
            attestation.project_id != batch.project_id
            or attestation.activation_generation != batch.activation_generation
            or attestation.channel_id != batch.channel_id
            or attestation.producer_id != batch.producer_id
            or attestation.timestamp_domain != batch.timestamp_domain
            or attestation.available is not True
            or attestation.quality not in (MeasurementQuality.GOOD, MeasurementQuality.SUSPECT)
            or attestation.payload_digest != digest
            or attestation.acquisition_frame_id != batch.acquisition_frame_id
            or not math.isclose(attestation.timestamp, batch.samples[-1].timestamp_s, rel_tol=0.0, abs_tol=1.0e-9)
        ):
            raise PermissionError("Hardware waveform attestation does not bind this exact frame and active channel.")
        if self._attestation_verifier(attestation, channel, digest) is not True:
            raise PermissionError("Hardware waveform-frame attestation was not authenticated.")
        key = (batch.project_id, batch.activation_generation, batch.channel_id)
        with self._sequence_lock:
            previous = self._last_frame_by_channel.get(key)
            if previous is not None:
                if attestation.sample_sequence <= previous[0]:
                    raise PermissionError("Hardware waveform frame sequence must increase monotonically.")
                if attestation.timestamp <= previous[1]:
                    raise PermissionError("Hardware waveform frame timestamp must increase monotonically.")
            result = self._condition(batch)
            self._last_frame_by_channel[key] = (attestation.sample_sequence, attestation.timestamp)
            return result



class WaveformExtractionStatus(Enum):
    AVAILABLE = "AVAILABLE"
    NOT_EVALUABLE = "NOT_EVALUABLE"


@dataclass(frozen=True, slots=True)
class WaveformExtractionDiagnostic:
    status: WaveformExtractionStatus
    code: str
    message: str
    channel_id: str
    source_result_type: str

    def __post_init__(self) -> None:
        if self.status is not WaveformExtractionStatus.NOT_EVALUABLE:
            raise ValueError("Extraction diagnostics are reserved for non-evaluable sources.")
        for name in ("code", "message", "channel_id", "source_result_type"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")


@dataclass(frozen=True, slots=True)
class SolverWaveformSourceBinding:
    """Engineer-authored mapping from an EMT branch end through a CT to a channel."""

    binding_id: str
    channel_id: str
    branch_id: str
    branch_terminal: str
    producer_id: str
    ct_equipment_id: str
    ct_primary_secondary_ratio: float
    polarity_multiplier: int
    ct_conversion_model: str
    revision: int = 1

    def __post_init__(self) -> None:
        for name in ("binding_id", "channel_id", "branch_id", "producer_id", "ct_equipment_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                raise ValueError(f"{name} must be a canonical non-empty string.")
        if self.branch_terminal not in {"FROM", "TO"}:
            raise ValueError("branch_terminal must explicitly select FROM or TO.")
        if isinstance(self.ct_primary_secondary_ratio, bool):
            raise TypeError("CT primary/secondary ratio must be numeric.")
        ratio = float(self.ct_primary_secondary_ratio)
        if not math.isfinite(ratio) or ratio <= 0.0:
            raise ValueError("CT primary/secondary ratio must be finite and positive.")
        if isinstance(self.polarity_multiplier, bool) or self.polarity_multiplier not in {-1, 1}:
            raise ValueError("polarity_multiplier must be explicitly configured as -1 or +1.")
        if self.ct_conversion_model != "IDEAL_LINEAR":
            raise ValueError("ct_conversion_model must explicitly select IDEAL_LINEAR; nonlinear saturation requires the CT dynamic model path.")
        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or self.revision < 1:
            raise ValueError("revision must be a positive integer.")
        object.__setattr__(self, "ct_primary_secondary_ratio", ratio)


@dataclass(frozen=True, slots=True)
class TimeDomainBranchCurrentResult:
    """Explicit EMT contract: instantaneous primary branch currents in amperes."""

    project_id: str
    activation_generation: int
    study_id: str
    study_revision: int
    solver_id: str
    time_s: tuple[float, ...]
    branch_currents_a: tuple[Mapping[str, tuple[float, float]], ...]
    waveform_model: str = "EMT_INSTANTANEOUS"

    def __post_init__(self) -> None:
        for name in ("project_id", "study_id", "solver_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")
        for name in ("activation_generation", "study_revision"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer.")
        if self.waveform_model != "EMT_INSTANTANEOUS":
            raise ValueError("Only explicitly declared instantaneous EMT current results are accepted.")
        times = tuple(float(value) for value in self.time_s)
        if len(times) < 2 or any(not math.isfinite(value) for value in times):
            raise ValueError("An EMT waveform requires at least two finite timestamps.")
        if any(right <= left for left, right in zip(times, times[1:])):
            raise ValueError("EMT timestamps must be strictly increasing.")
        samples = tuple(self.branch_currents_a)
        if len(samples) != len(times):
            raise ValueError("Each EMT timestamp must have one branch-current sample.")
        expected = None
        frozen = []
        for index, sample in enumerate(samples):
            if not isinstance(sample, Mapping):
                raise TypeError("EMT branch-current samples must be mappings.")
            keys = set(sample)
            if expected is None:
                expected = keys
            elif keys != expected:
                raise ValueError(f"EMT branch identities changed at sample {index}.")
            converted = {}
            for branch_id, pair in sample.items():
                if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                    raise ValueError("Each branch current must contain explicit FROM and TO values.")
                values = tuple(float(value) for value in pair)
                if any(not math.isfinite(value) for value in values):
                    raise ValueError("EMT branch current values must be finite.")
                converted[str(branch_id)] = values
            frozen.append(MappingProxyType(converted))
        object.__setattr__(self, "time_s", times)
        object.__setattr__(self, "branch_currents_a", tuple(frozen))


class SolverWaveformSourceManager:
    """Project-scoped authoring and extraction manager; no electrical values are inferred."""

    def __init__(self, project_id: str, activation_generation: int) -> None:
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("project_id must be a non-empty string.")
        if isinstance(activation_generation, bool) or not isinstance(activation_generation, int) or activation_generation < 1:
            raise ValueError("activation_generation must be a positive integer.")
        self.project_id = project_id
        self.activation_generation = activation_generation
        self._bindings: dict[str, SolverWaveformSourceBinding] = {}

    @property
    def bindings(self) -> tuple[SolverWaveformSourceBinding, ...]:
        return tuple(self._bindings[key] for key in sorted(self._bindings))

    def upsert(self, binding: SolverWaveformSourceBinding) -> SolverWaveformSourceBinding:
        if not isinstance(binding, SolverWaveformSourceBinding):
            raise TypeError("binding must be SolverWaveformSourceBinding.")
        current = self._bindings.get(binding.channel_id)
        revision = 1 if current is None else current.revision + 1
        updated = SolverWaveformSourceBinding(
            binding_id=binding.binding_id, channel_id=binding.channel_id,
            branch_id=binding.branch_id, branch_terminal=binding.branch_terminal,
            producer_id=binding.producer_id, ct_equipment_id=binding.ct_equipment_id,
            ct_primary_secondary_ratio=binding.ct_primary_secondary_ratio,
            polarity_multiplier=binding.polarity_multiplier, ct_conversion_model=binding.ct_conversion_model, revision=revision,
        )
        self._bindings[binding.channel_id] = updated
        return updated

    def remove(self, channel_id: str) -> None:
        try:
            del self._bindings[channel_id]
        except KeyError as exc:
            raise KeyError(f"No solver waveform binding exists for channel {channel_id!r}.") from exc

    def extract(self, result: Any, *, channel_id: str) -> SampledWaveformBatch | WaveformExtractionDiagnostic:
        binding = self._bindings.get(channel_id)
        if binding is None:
            return WaveformExtractionDiagnostic(
                WaveformExtractionStatus.NOT_EVALUABLE, "SOURCE_BINDING_MISSING",
                "No engineer-authored branch-end/CT/channel association exists.",
                channel_id, type(result).__name__,
            )
        if not isinstance(result, TimeDomainBranchCurrentResult):
            return WaveformExtractionDiagnostic(
                WaveformExtractionStatus.NOT_EVALUABLE, "TIME_DOMAIN_WAVEFORM_UNAVAILABLE",
                "The supplied study result is not an instantaneous EMT waveform. Phasor trajectories cannot be converted into samples by taking magnitude/real part or by interpolation.",
                channel_id, type(result).__name__,
            )
        if result.project_id != self.project_id or result.activation_generation != self.activation_generation:
            return WaveformExtractionDiagnostic(
                WaveformExtractionStatus.NOT_EVALUABLE, "STALE_PROJECT_ACTIVATION",
                "EMT result belongs to a different project activation.",
                channel_id, type(result).__name__,
            )
        values = []
        side_index = 0 if binding.branch_terminal == "FROM" else 1
        for index, sample in enumerate(result.branch_currents_a):
            pair = sample.get(binding.branch_id)
            if pair is None:
                return WaveformExtractionDiagnostic(
                    WaveformExtractionStatus.NOT_EVALUABLE, "BRANCH_OUTPUT_MISSING",
                    f"Branch {binding.branch_id!r} is absent from EMT sample {index}.",
                    channel_id, type(result).__name__,
                )
            secondary_a = pair[side_index] * binding.polarity_multiplier / binding.ct_primary_secondary_ratio
            values.append(SampledValue(result.time_s[index], secondary_a))
        return SampledWaveformBatch(
            source_kind=WaveformSourceKind.SOLVER,
            project_id=result.project_id,
            activation_generation=result.activation_generation,
            channel_id=binding.channel_id,
            producer_id=binding.producer_id,
            quantity_id=f"CT:{binding.ct_equipment_id}:I_SECONDARY",
            unit="A",
            timestamp_domain="SIMULATION_TIME",
            samples=tuple(values),
            provenance={
                "study_id": result.study_id,
                "study_revision": result.study_revision,
                "solver_id": result.solver_id,
                "source_equipment_id": binding.ct_equipment_id,
                "branch_id": binding.branch_id,
                "branch_terminal": binding.branch_terminal,
                "binding_id": binding.binding_id,
                "binding_revision": binding.revision,
                "ct_primary_secondary_ratio": binding.ct_primary_secondary_ratio,
                "polarity_multiplier": binding.polarity_multiplier,
                "ct_conversion_model": binding.ct_conversion_model,
                "source_current_unit": "A",
                "waveform_model": result.waveform_model,
            },
        )


__all__ = [
    "WaveformSourceKind", "WaveformAcquisitionAdapter", "SampledWaveformBatch", "WaveformConditioningResult",
    "SolverWaveformProducerAdapter", "HardwareWaveformProducerAdapter",
    "waveform_payload_digest", "WaveformExtractionStatus", "WaveformExtractionDiagnostic",
    "SolverWaveformSourceBinding", "TimeDomainBranchCurrentResult", "SolverWaveformSourceManager",
]
