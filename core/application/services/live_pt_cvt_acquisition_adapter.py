"""Authenticated live PT/CVT acquisition-to-channel adapter.

Deployment callbacks own device signature verification and output attestation
issuance. This module never invents signatures, clocks, sequences or frame IDs.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import math
from typing import Any, Callable

from core.application.services.measurement_channel_service import MeasurementChannelService, MeasurementSampleAttestation
from core.measurement.measurement_channel import MeasurementQuality
from core.measurement.measurement_generation import LiveMeasurementSourceContext, MeasurementGeneration


@dataclass(frozen=True, slots=True)
class LivePTCVTRawSample:
    """One device-authenticated primary phasor capture."""
    producer_id: str
    timestamp: float
    timestamp_domain: str
    sample_sequence: int
    quality: MeasurementQuality
    available: bool
    acquisition_frame_id: str
    primary_voltage_phasor: complex
    payload: bytes
    payload_digest: str
    signature: str

    def __post_init__(self) -> None:
        for name in ("producer_id", "timestamp_domain", "acquisition_frame_id", "payload_digest", "signature"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                raise ValueError(f"{name} must be a canonical non-empty string.")
        if isinstance(self.timestamp, bool) or not isinstance(self.timestamp, (int, float)) or not math.isfinite(self.timestamp):
            raise ValueError("timestamp must be a finite real number.")
        if isinstance(self.sample_sequence, bool) or not isinstance(self.sample_sequence, int) or self.sample_sequence < 0:
            raise ValueError("sample_sequence must be a non-negative integer.")
        if not isinstance(self.quality, MeasurementQuality):
            raise TypeError("quality must be MeasurementQuality.")
        if not isinstance(self.available, bool):
            raise TypeError("available must be bool.")
        if not isinstance(self.primary_voltage_phasor, complex):
            raise TypeError("primary_voltage_phasor must be complex RMS voltage.")
        if not math.isfinite(self.primary_voltage_phasor.real) or not math.isfinite(self.primary_voltage_phasor.imag):
            raise ValueError("primary_voltage_phasor components must be finite.")
        if not isinstance(self.payload, bytes) or not self.payload:
            raise TypeError("payload must be non-empty exact device payload bytes.")
        if len(self.payload_digest) != 64 or any(c not in "0123456789abcdef" for c in self.payload_digest):
            raise ValueError("payload_digest must be lowercase SHA-256 hex.")


class LivePTCVTAcquisitionAdapter:
    """Authenticate, convert and publish live PT/CVT samples.

    The raw verifier must bind the exact payload bytes, decoded phasor, source
    and oriented terminal, timestamp, sequence and frame ID. The attestation
    issuer signs the converted secondary sample; MeasurementChannelService
    independently verifies that output attestation against the final value.
    Both are mandatory deployment-provided trust integrations.
    """

    def __init__(self, *, channel_service: MeasurementChannelService,
                 raw_input_verifier: Callable[[LivePTCVTRawSample, Any, Any], bool],
                 attestation_issuer: Callable[[LivePTCVTRawSample, Any, complex, str, int], MeasurementSampleAttestation],
                 measurement_generation: MeasurementGeneration | None = None) -> None:
        if not isinstance(channel_service, MeasurementChannelService):
            raise TypeError("channel_service must be MeasurementChannelService.")
        if not callable(raw_input_verifier) or not callable(attestation_issuer):
            raise TypeError("Deployment raw verifier and attestation issuer are mandatory callables.")
        self._channel_service = channel_service
        self._raw_input_verifier = raw_input_verifier
        self._attestation_issuer = attestation_issuer
        self._measurement_generation = measurement_generation or MeasurementGeneration()

    def publish_primary_phasor(self, *, context: LiveMeasurementSourceContext, source: Any,
                               channel_id: str, sample: LivePTCVTRawSample) -> Any:
        if not isinstance(context, LiveMeasurementSourceContext):
            raise TypeError("context must be LiveMeasurementSourceContext.")
        if not isinstance(sample, LivePTCVTRawSample):
            raise TypeError("sample must be LivePTCVTRawSample.")
        if source is None or getattr(source, "id", None) != context.source_id:
            raise ValueError("Canonical PT/CVT source does not match acquisition context.")
        if sha256(sample.payload).hexdigest() != sample.payload_digest:
            raise PermissionError("Raw PT/CVT payload digest does not match supplied device payload.")
        try:
            verified = self._raw_input_verifier(sample, source, context.source_terminal)
        except Exception as exc:
            raise PermissionError("Raw PT/CVT device authentication failed.") from exc
        if verified is not True:
            raise PermissionError("Raw PT/CVT device payload was not authenticated.")
        channel = self._channel_service.require(channel_id)
        if getattr(channel, "producer_id", None) != sample.producer_id:
            raise PermissionError("Raw PT/CVT producer does not match configured channel producer.")
        if sample.timestamp_domain != self._channel_service.clock_domain:
            raise PermissionError("Raw PT/CVT timestamp domain does not match trusted Application clock domain.")
        project_id = self._channel_service.project_id
        generation = self._channel_service.activation_generation
        if not isinstance(project_id, str) or not project_id or generation < 1:
            raise RuntimeError("PT/CVT acquisition requires an active project measurement context.")
        secondary = self._measurement_generation.generate_voltage_phasor(
            context, source, channel, sample.primary_voltage_phasor
        )
        if not isinstance(secondary, complex):
            raise TypeError("PT/CVT conversion must produce a complex secondary-voltage phasor.")
        attestation = self._attestation_issuer(sample, channel, secondary, project_id, generation)
        if not isinstance(attestation, MeasurementSampleAttestation):
            raise TypeError("Deployment attestation issuer must return MeasurementSampleAttestation.")
        expected = {
            "producer_id": sample.producer_id, "project_id": project_id,
            "activation_generation": generation, "timestamp": sample.timestamp,
            "timestamp_domain": sample.timestamp_domain, "sample_sequence": sample.sample_sequence,
            "channel_id": channel.id, "quality": sample.quality, "available": sample.available,
            "payload_digest": sample.payload_digest, "acquisition_frame_id": sample.acquisition_frame_id,
        }
        for field, value in expected.items():
            if getattr(attestation, field) != value:
                raise PermissionError(f"Output attestation does not preserve authenticated raw field {field!r}.")
        return self._channel_service.publish_sample(
            channel.id, secondary, attestation=attestation,
            quality=sample.quality, available=sample.available,
        )


__all__ = ["LivePTCVTRawSample", "LivePTCVTAcquisitionAdapter"]
