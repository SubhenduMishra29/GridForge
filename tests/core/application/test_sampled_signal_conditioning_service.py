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


def test_solver_waveform_adapter_preserves_project_generation_and_source_provenance():
    from types import SimpleNamespace
    from core.application.services.waveform_producer_adapters import (
        SampledWaveformBatch, SolverWaveformProducerAdapter, WaveformSourceKind,
    )
    service = SampledSignalConditioningService()
    service.activate_project("P-SOLVER", activation_generation=7)
    service.configure_channel(channel_id="CH-A", profile=_profile(),
        window_cycles=1.0, nominal_frequency_hz=50.0)
    channel = SimpleNamespace(unit="A", producer_id="SOLVER", timestamp_domain="SIMULATION_TIME")
    adapter = SolverWaveformProducerAdapter(service, lambda channel_id: channel)
    batch = SampledWaveformBatch(
        source_kind=WaveformSourceKind.SOLVER, project_id="P-SOLVER",
        activation_generation=7, channel_id="CH-A", producer_id="SOLVER",
        quantity_id="branch-current:BR-01:from", unit="A",
        timestamp_domain="SIMULATION_TIME",
        samples=tuple(SampledValue(index / 4000.0, 2.0) for index in range(40)),
        provenance={"study_id": "STUDY-01", "study_revision": 3,
            "solver_id": "TRANSIENT-STABILITY", "source_equipment_id": "BR-01"},
    )
    result = adapter.condition(batch)
    assert result.conditioned.activation_generation == 7
    assert result.source_provenance["study_revision"] == 3
    assert result.conditioned.filtered_samples


def test_solver_waveform_adapter_rejects_stale_activation_generation():
    from types import SimpleNamespace
    from core.application.services.waveform_producer_adapters import (
        SampledWaveformBatch, SolverWaveformProducerAdapter, WaveformSourceKind,
    )
    service = SampledSignalConditioningService()
    service.activate_project("P-SOLVER", activation_generation=8)
    service.configure_channel(channel_id="CH-A", profile=_profile(),
        window_cycles=1.0, nominal_frequency_hz=50.0)
    adapter = SolverWaveformProducerAdapter(service, lambda channel_id: SimpleNamespace(
        unit="A", producer_id="SOLVER", timestamp_domain="SIMULATION_TIME"))
    batch = SampledWaveformBatch(
        source_kind=WaveformSourceKind.SOLVER, project_id="P-SOLVER",
        activation_generation=7, channel_id="CH-A", producer_id="SOLVER",
        quantity_id="branch-current", unit="A", timestamp_domain="SIMULATION_TIME",
        samples=(SampledValue(0.0, 1.0), SampledValue(1 / 4000.0, 1.0)),
        provenance={"study_id": "S-1", "study_revision": 1,
            "solver_id": "TRANSIENT", "source_equipment_id": "BR-1"},
    )
    with pytest.raises(PermissionError, match="stale project activation"):
        adapter.condition(batch)


def test_hardware_waveform_adapter_verifies_complete_frame_digest():
    from types import SimpleNamespace
    from core.application.services.measurement_channel_service import MeasurementSampleAttestation
    from core.application.services.waveform_producer_adapters import (
        HardwareWaveformProducerAdapter, SampledWaveformBatch,
        WaveformSourceKind, waveform_payload_digest,
    )
    from core.measurement.measurement_channel import MeasurementQuality
    service = SampledSignalConditioningService()
    service.activate_project("P-HW", activation_generation=4)
    service.configure_channel(channel_id="CH-A", profile=_profile(),
        window_cycles=1.0, nominal_frequency_hz=50.0)
    channel = SimpleNamespace(unit="A", producer_id="DAQ-01", timestamp_domain="DAQ-CLOCK")
    samples = tuple(SampledValue(index / 4000.0, 3.0) for index in range(40))
    digest = waveform_payload_digest(
        project_id="P-HW", activation_generation=4, channel_id="CH-A",
        producer_id="DAQ-01", quantity_id="CT-01:secondary-current",
        unit="A", timestamp_domain="DAQ-CLOCK", samples=samples,
        acquisition_frame_id="FRAME-9")
    attestation = MeasurementSampleAttestation(
        producer_id="DAQ-01", project_id="P-HW", activation_generation=4,
        timestamp=samples[-1].timestamp_s, timestamp_domain="DAQ-CLOCK",
        sample_sequence=9, signature="signed-frame", channel_id="CH-A",
        quality=MeasurementQuality.GOOD, available=True,
        payload_digest=digest, acquisition_frame_id="FRAME-9")
    batch = SampledWaveformBatch(
        source_kind=WaveformSourceKind.HARDWARE, project_id="P-HW",
        activation_generation=4, channel_id="CH-A", producer_id="DAQ-01",
        quantity_id="CT-01:secondary-current", unit="A",
        timestamp_domain="DAQ-CLOCK", samples=samples,
        provenance={"device_id": "DAQ-01", "frame_sequence": 9},
        attestation=attestation, acquisition_frame_id="FRAME-9")
    verified = []
    adapter = HardwareWaveformProducerAdapter(
        service, lambda channel_id: channel,
        attestation_verifier=lambda envelope, resolved, payload:
            (verified.append((envelope, resolved, payload)) or True))
    result = adapter.condition(batch)
    assert len(verified) == 1
    assert verified[0][2] == digest
    assert result.conditioned.filtered_samples


def test_hardware_waveform_adapter_fails_closed_without_verifier():
    from types import SimpleNamespace
    from core.application.services.measurement_channel_service import MeasurementSampleAttestation
    from core.application.services.waveform_producer_adapters import (
        HardwareWaveformProducerAdapter, SampledWaveformBatch,
        WaveformSourceKind, waveform_payload_digest,
    )
    from core.measurement.measurement_channel import MeasurementQuality
    service = SampledSignalConditioningService()
    service.activate_project("P-HW")
    service.configure_channel(channel_id="CH-A", profile=_profile(),
        window_cycles=1.0, nominal_frequency_hz=50.0)
    samples = (SampledValue(0.0, 1.0), SampledValue(1 / 4000.0, 1.0))
    digest = waveform_payload_digest(
        project_id="P-HW", activation_generation=1, channel_id="CH-A",
        producer_id="DAQ-01", quantity_id="current", unit="A",
        timestamp_domain="DAQ-CLOCK", samples=samples,
        acquisition_frame_id="FRAME-1")
    attestation = MeasurementSampleAttestation(
        producer_id="DAQ-01", project_id="P-HW", activation_generation=1,
        timestamp=samples[-1].timestamp_s, timestamp_domain="DAQ-CLOCK",
        sample_sequence=1, signature="signed", channel_id="CH-A",
        quality=MeasurementQuality.GOOD, available=True,
        payload_digest=digest, acquisition_frame_id="FRAME-1")
    batch = SampledWaveformBatch(
        source_kind=WaveformSourceKind.HARDWARE, project_id="P-HW",
        activation_generation=1, channel_id="CH-A", producer_id="DAQ-01",
        quantity_id="current", unit="A", timestamp_domain="DAQ-CLOCK",
        samples=samples, provenance={"device_id": "DAQ-01"},
        attestation=attestation, acquisition_frame_id="FRAME-1")
    adapter = HardwareWaveformProducerAdapter(
        service, lambda channel_id: SimpleNamespace(
            unit="A", producer_id="DAQ-01", timestamp_domain="DAQ-CLOCK"),
        attestation_verifier=None)
    with pytest.raises(PermissionError, match="verifier is not configured"):
        adapter.condition(batch)


def test_hardware_waveform_adapter_rejects_replayed_frame_sequence():
    from types import SimpleNamespace
    from core.application.services.measurement_channel_service import MeasurementSampleAttestation
    from core.application.services.waveform_producer_adapters import (
        HardwareWaveformProducerAdapter, SampledWaveformBatch,
        WaveformSourceKind, waveform_payload_digest,
    )
    from core.measurement.measurement_channel import MeasurementQuality
    service = SampledSignalConditioningService()
    service.activate_project("P-HW")
    service.configure_channel(channel_id="CH-A", profile=_profile(),
        window_cycles=1.0, nominal_frequency_hz=50.0)
    samples = (SampledValue(0.0, 1.0), SampledValue(1 / 4000.0, 1.0))
    def make_batch(sequence):
        frame_id = f"FRAME-{sequence}"
        digest = waveform_payload_digest(
            project_id="P-HW", activation_generation=1, channel_id="CH-A",
            producer_id="DAQ-01", quantity_id="current", unit="A",
            timestamp_domain="DAQ-CLOCK", samples=samples,
            acquisition_frame_id=frame_id)
        attestation = MeasurementSampleAttestation(
            producer_id="DAQ-01", project_id="P-HW", activation_generation=1,
            timestamp=samples[-1].timestamp_s, timestamp_domain="DAQ-CLOCK",
            sample_sequence=sequence, signature="signed", channel_id="CH-A",
            quality=MeasurementQuality.GOOD, available=True,
            payload_digest=digest, acquisition_frame_id=frame_id)
        return SampledWaveformBatch(
            source_kind=WaveformSourceKind.HARDWARE, project_id="P-HW",
            activation_generation=1, channel_id="CH-A", producer_id="DAQ-01",
            quantity_id="current", unit="A", timestamp_domain="DAQ-CLOCK",
            samples=samples, provenance={"device_id": "DAQ-01"},
            attestation=attestation, acquisition_frame_id=frame_id)
    adapter = HardwareWaveformProducerAdapter(
        service, lambda channel_id: SimpleNamespace(
            unit="A", producer_id="DAQ-01", timestamp_domain="DAQ-CLOCK"),
        attestation_verifier=lambda *_args: True)
    adapter.condition(make_batch(1))
    with pytest.raises(PermissionError, match="sequence must increase"):
        adapter.condition(make_batch(1))
