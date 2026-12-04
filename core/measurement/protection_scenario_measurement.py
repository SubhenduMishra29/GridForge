"""Detached Protection Study samples from explicit fault contributions.

Instrument conversion and channel engineering conversion are separate stages.
CT adapters return canonical CT-secondary amperes after applying the physical
CT ratio/polarity once; the PT/CVT adapter returns secondary volts after its
instrument ratio and supported instrument polarity/displacement model. These
detached values do not include MeasurementChannel.scale or
MeasurementChannel.polarity. The Application applies those channel factors
exactly once when it builds the protection input snapshot. No adapter mutates
live MeasurementChannel state.

The terminal-current adapter consumes the exact equipment endpoint persisted
in the protection binding. The legacy Branch FROM/TO conversion remains
available for compatibility. Samples retain instrument and channel basis
identity so stale or mismatched measurement references fail closed.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from math import cos, isfinite, radians, sin, sqrt
from types import MappingProxyType
from typing import Any, Mapping

from core.measurement.measurement_channel import MeasurementChannel
from core.measurement.measurement_generation import (
    MeasurementGeneration,
    PreparedMeasurementContext,
)
from core.model import EndpointReference
from core.network import CTMeasurementAssociation
from core.protection.protection_measurement_binding import ProtectionMeasurementBinding
from core.solver.short_circuit.result import ContributionStatus, ShortCircuitResult


_CBCT_MEMBER_CONVERSION_TOKEN = object()


@dataclass(frozen=True, slots=True)
class ProtectionScenarioMeasurementSample:
    """Immutable CT-secondary sample before channel engineering factors.

    The value is in canonical secondary amperes after the CT ratio and
    physical CT polarity have been applied by MeasurementGeneration. It is
    deliberately not multiplied by MeasurementChannel.scale or
    MeasurementChannel.polarity; the Application applies those once when
    constructing the protection input snapshot.
    """

    scenario_id: str
    binding_id: str
    protection_element_id: str
    relay_input_id: str
    channel_id: str
    instrument_id: str
    quantity_key: str
    phase_or_sequence: str
    value: complex
    unit: str
    reference_basis_id: str
    provenance: Mapping[str, Any]
    acquisition_frame_id: str | None = None

    def __post_init__(self) -> None:
        for name in (
            "scenario_id", "binding_id", "protection_element_id", "relay_input_id",
            "channel_id", "instrument_id", "quantity_key", "phase_or_sequence",
            "unit", "reference_basis_id",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")
            object.__setattr__(self, name, value.strip())
        current = complex(self.value)
        if not isfinite(current.real) or not isfinite(current.imag):
            raise ValueError("Scenario measurement value must be finite.")
        object.__setattr__(self, "value", current)
        if self.unit != "A":
            raise ValueError("CT scenario current samples must use the canonical ampere unit A.")
        if not isinstance(self.provenance, Mapping):
            raise TypeError("provenance must be a mapping.")
        provenance = dict(self.provenance)
        frame = self.acquisition_frame_id
        if frame is None:
            project_id, generation, revision = provenance.get("project_id"), provenance.get("activation_generation"), provenance.get("topology_revision")
            if isinstance(project_id, str) and project_id.strip() and isinstance(generation, int) and not isinstance(generation, bool) and isinstance(revision, int) and not isinstance(revision, bool):
                frame = f"SC-FRAME:v1:{project_id.strip()}:{generation}:{revision}:{self.scenario_id}:{provenance.get('fault_bus_id')}"
        if frame is not None:
            if not isinstance(frame, str) or not frame.strip():
                raise ValueError("acquisition_frame_id must be a non-empty string or None.")
            object.__setattr__(self, "acquisition_frame_id", frame.strip())
        object.__setattr__(self, "provenance", MappingProxyType(provenance))


@dataclass(frozen=True, slots=True)
class ProtectionScenarioVoltagePhasorSample:
    """Detached PT/CVT secondary-voltage phasor before channel factors.

    The value includes the instrument ratio and the supported instrument
    polarity/phase-displacement model. It excludes MeasurementChannel.scale
    and MeasurementChannel.polarity, which the Application applies once when
    constructing the protection input snapshot.
    """
    scenario_id: str
    binding_id: str
    protection_element_id: str
    relay_input_id: str
    channel_id: str
    instrument_id: str
    quantity_key: str
    phase_or_sequence: str
    value: complex
    unit: str
    reference_basis_id: str
    acquisition_frame_id: str
    provenance: Mapping[str, Any]

    def __post_init__(self) -> None:
        for name in ("scenario_id", "binding_id", "protection_element_id", "relay_input_id", "channel_id", "instrument_id", "quantity_key", "phase_or_sequence", "unit", "reference_basis_id", "acquisition_frame_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")
            object.__setattr__(self, name, value.strip())
        phasor = complex(self.value)
        if not isfinite(phasor.real) or not isfinite(phasor.imag):
            raise ValueError("Scenario voltage phasor must be finite.")
        object.__setattr__(self, "value", phasor)
        if self.unit != "V" or abs(phasor) <= 0.0:
            raise ValueError("PT/CVT voltage phasor must be non-zero and use canonical V units.")
        if not isinstance(self.provenance, Mapping):
            raise TypeError("provenance must be a mapping.")
        object.__setattr__(self, "provenance", MappingProxyType(dict(self.provenance)))


class ProtectionScenarioMeasurementAdapter:
    """Convert explicitly bound terminal/Branch contributions into detached CT samples."""

    @staticmethod
    def _scenario_acquisition_frame_id(scenario_id: str, result: ShortCircuitResult) -> str:
        p = result.provenance
        project_id, generation, revision = p.get("project_id"), p.get("activation_generation"), p.get("topology_revision")
        if not isinstance(project_id, str) or not project_id.strip() or isinstance(generation, bool) or not isinstance(generation, int) or isinstance(revision, bool) or not isinstance(revision, int):
            raise ValueError("Result lacks project, activation-generation, or topology provenance.")
        return f"SC-FRAME:v1:{project_id.strip()}:{generation}:{revision}:{scenario_id}:{result.fault_bus_id}"

    def convert_pt_cvt_voltage_phasor_sample(
        self, *, scenario_id: str, binding: ProtectionMeasurementBinding,
        result: ShortCircuitResult, instrument: Any, channel: MeasurementChannel,
        association: Any, network: Any,
    ) -> ProtectionScenarioVoltagePhasorSample:
        """Convert solved sequence Bus phasors through an explicit PT/CVT association."""
        from core.network.connectivity import ConnectivityResolver
        if not isinstance(binding, ProtectionMeasurementBinding) or not isinstance(result, ShortCircuitResult):
            raise TypeError("A typed protection binding and ShortCircuitResult are required.")
        if not isinstance(channel, MeasurementChannel):
            raise TypeError("channel must be a MeasurementChannel.")
        if binding.measurement_type.strip().lower() != "voltage":
            raise ValueError("PT/CVT conversion requires a voltage measurement binding.")
        if binding.result_quantity != "sequence_bus_voltages_pu":
            raise ValueError("PT/CVT binding must explicitly select the sequence_bus_voltages_pu result member.")
        instrument_id = getattr(instrument, "id", None)
        if instrument_id != binding.instrument_id or instrument_id != binding.source_equipment_id or network.get_by_identity(instrument_id) is not instrument:
            raise ValueError("Voltage binding and canonical PT/CVT identity do not match.")
        instrument_type_value = getattr(instrument, "element_type", type(instrument).__name__)
        instrument_type = str(getattr(instrument_type_value, "value", instrument_type_value)).strip().upper()
        if instrument_type not in {"PT", "CVT"} or association.instrument_type != instrument_type or association.instrument_id != instrument_id:
            raise ValueError("PT/CVT instrument and association identity/type do not match.")
        if association.topology_revision != result.provenance.get("topology_revision") or not association.in_service or not bool(getattr(instrument, "in_service", False)):
            raise ValueError("PT/CVT association is stale or the instrument is out of service.")
        if binding.source_endpoint_reference not in {association.primary_a_terminal_reference, association.primary_b_terminal_reference}:
            raise ValueError("Binding source endpoint is not an associated PT/CVT primary terminal.")
        if getattr(channel.signal_type, "value", channel.signal_type) != "VOLTAGE" or channel.source_id != instrument_id or channel.id != binding.channel_id:
            raise ValueError("Voltage channel type/identity does not match the PT/CVT binding.")
        if channel.source_terminal != association.secondary_a_terminal_reference or channel.secondary_terminal != association.secondary_b_terminal_reference:
            raise ValueError("Voltage channel must bind the complete ordered PT/CVT secondary terminal pair.")
        ratio = float(getattr(instrument, "voltage_ratio"))
        if not isfinite(ratio) or ratio <= 0.0 or abs(ratio - binding.instrument_ratio) > max(1e-9, ratio * 1e-9):
            raise ValueError("Binding ratio does not match the authoritative PT/CVT voltage ratio.")

        role_a, role_b = association.primary_a_conductor_role, association.primary_b_conductor_role
        if association.primary_connection_arrangement != "PHASE_TO_PHASE":
            raise ValueError("Phase-to-neutral phasors are refused until a solved neutral conductor potential is available.")
        pairs = {frozenset(("A","B")):("AB",("A","B")),frozenset(("B","C")):("BC",("B","C")),frozenset(("C","A")):("CA",("C","A"))}
        if frozenset((role_a, role_b)) not in pairs:
            raise ValueError("PT/CVT primary roles do not form a supported phase pair.")
        phase_name, canonical_roles = pairs[frozenset((role_a, role_b))]
        if binding.phase_or_sequence.strip().upper() != phase_name or getattr(channel.phase, "value", channel.phase) != phase_name:
            raise ValueError("Binding and channel phase must match the PT/CVT primary conductor pair.")
        phase_displacement_deg = 0.0
        if instrument_type == "PT":
            phase_displacement_deg = float(getattr(instrument, "phase_displacement_deg"))
            if not isfinite(phase_displacement_deg):
                raise ValueError("PT phase displacement must be finite.")
            # Canonical PT convention: signed delta is the physical secondary
            # phasor angle relative to the ideal ratio-scaled primary phasor.
            # The producer models that physical output; it does not remove it.
            phase_factor = complex(cos(radians(phase_displacement_deg)), sin(radians(phase_displacement_deg)))
            polarity_sign = 1.0
        else:
            polarity = getattr(getattr(instrument, "polarity", None), "value", getattr(instrument, "polarity", None))
            if polarity not in {"NORMAL", "REVERSED"}:
                raise ValueError(f"Unsupported CVT polarity {polarity!r}.")
            polarity_sign = 1.0 if polarity == "NORMAL" else -1.0
            phase_factor = 1.0 + 0.0j

        status = getattr(result.values.get("sequence_bus_voltage_status"), "value", result.values.get("sequence_bus_voltage_status"))
        records, bases = result.values.get("sequence_bus_voltages_pu"), result.provenance.get("bus_voltage_bases_kv")
        if status != "COMPLETE" or not isinstance(records, Mapping) or not isinstance(bases, Mapping) or result.provenance.get("calculation_domain") == "PHASE_DOMAIN":
            raise ValueError("Complete sequence-domain Bus voltage phasors and voltage bases are required.")
        resolver = ConnectivityResolver(network)
        def bus_id(endpoint: Any) -> str:
            if endpoint.is_bus: return str(endpoint.bus_reference.object_id)
            if endpoint.is_terminal:
                resolved = resolver.bus_for_terminal(endpoint.terminal_reference)
                if resolved is not None: return str(resolved)
            raise ValueError(f"PT/CVT primary endpoint {endpoint!s} does not resolve to one Bus.")
        bus_a, bus_b = bus_id(association.primary_a_network_endpoint), bus_id(association.primary_b_network_endpoint)
        frame_id = self._scenario_acquisition_frame_id(scenario_id, result)

        def phase_v(bus: str, role: str) -> complex:
            record, base = records.get(bus), bases.get(bus)
            if not isinstance(record, Mapping) or not all(
                key in record for key in ("positive", "negative", "zero")
            ):
                raise ValueError(
                    f"Complete positive-, negative- and zero-sequence voltages "
                    f"are required for Bus {bus!r}."
                )
            if isinstance(base, bool) or not isinstance(base, (int,float)) or not isfinite(float(base)) or float(base) <= 0:
                raise ValueError(f"Bus {bus!r} has no valid voltage base.")
            raw_sequence_values = (
                record["positive"], record["negative"], record["zero"]
            )
            if any(
                isinstance(value, bool)
                or not isinstance(value, (int, float, complex))
                for value in raw_sequence_values
            ):
                raise ValueError(
                    f"Bus {bus!r} sequence-voltage members must be numeric phasors."
                )
            try:
                v1, v2, v0 = (
                    complex(value) for value in raw_sequence_values
                )
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError(
                    f"Bus {bus!r} has an invalid sequence-voltage phasor."
                ) from exc
            if not all(
                isfinite(component)
                for phasor in (v1, v2, v0)
                for component in (phasor.real, phasor.imag)
            ):
                raise ValueError(
                    f"Bus {bus!r} has a non-finite sequence-voltage phasor."
                )
            alpha=complex(-0.5,sqrt(3.0)/2.0)
            if role=="A": pu=v0+v1+v2
            elif role=="B": pu=v0+(alpha**2)*v1+alpha*v2
            elif role=="C": pu=v0+alpha*v1+(alpha**2)*v2
            else: raise ValueError(f"Unsupported primary phase role {role!r}.")
            return pu*(float(base)*1000.0/sqrt(3.0))
        primary=phase_v(bus_a,role_a)-phase_v(bus_b,role_b)
        if (role_a,role_b)!=canonical_roles: primary=-primary
        secondary=primary/ratio*polarity_sign*phase_factor
        if abs(secondary)<=0: raise ValueError("Zero PT/CVT phasor cannot provide directional polarization.")
        basis=f"PTCVT_SECONDARY_V:v1:{instrument_id}:{phase_name}:{ratio:.12g}:{polarity_sign:+.0f}:{phase_displacement_deg:.12g}:{frame_id}"
        provenance={"project_id":result.provenance.get("project_id"),"activation_generation":result.provenance.get("activation_generation"),"topology_revision":result.provenance.get("topology_revision"),"fault_bus_id":result.fault_bus_id,"fault_type":getattr(result.fault_type,"value",result.fault_type),"sequence_bus_voltage_status":status,"primary_a_bus_id":bus_a,"primary_b_bus_id":bus_b,"primary_a_conductor_role":role_a,"primary_b_conductor_role":role_b,"primary_connection_arrangement":association.primary_connection_arrangement,"voltage_base_a_kv":bases.get(bus_a),"voltage_base_b_kv":bases.get(bus_b),"instrument_ratio":ratio,"polarity_sign":polarity_sign,"phase_displacement_deg":phase_displacement_deg,"phase_displacement_convention":"SIGNED_SECONDARY_RELATIVE_TO_IDEAL_PRIMARY","phase_factor":phase_factor,"association_topology_revision":association.topology_revision,"primary_phasor_v":primary,"voltage_units":"V","voltage_basis":"RMS_PHASE_TO_PHASE"}
        return ProtectionScenarioVoltagePhasorSample(scenario_id=scenario_id,binding_id=binding.binding_id,protection_element_id=binding.protection_element_id,relay_input_id=binding.relay_input_id,channel_id=channel.id,instrument_id=instrument_id,quantity_key="sequence_bus_voltages_pu",phase_or_sequence=phase_name,value=secondary,unit="V",reference_basis_id=basis,acquisition_frame_id=frame_id,provenance=provenance)

    def __init__(self, generation: MeasurementGeneration | None = None) -> None:
        self._generation = generation or MeasurementGeneration()
        if not isinstance(self._generation, MeasurementGeneration):
            raise TypeError("generation must be a MeasurementGeneration.")

    @staticmethod
    def _validate_phase_channel(
        binding: ProtectionMeasurementBinding,
        channel: MeasurementChannel,
        *,
        cbct_member_token: object | None = None,
    ) -> None:
        """Reject a CT binding whose declared phase differs from its channel."""
        if cbct_member_token is _CBCT_MEMBER_CONVERSION_TOKEN:
            return
        declared = binding.phase_or_sequence.strip().upper()
        aliases = {
            "IA": "A", "IB": "B", "IC": "C",
            "I1": "POSITIVE_SEQUENCE",
            "I2": "NEGATIVE_SEQUENCE",
            "I0": "ZERO_SEQUENCE",
        }
        expected_phase = aliases.get(declared, declared)
        channel_phase = getattr(channel.phase, "value", channel.phase)
        if expected_phase not in {
            "A", "B", "C", "N",
            "POSITIVE_SEQUENCE", "NEGATIVE_SEQUENCE", "ZERO_SEQUENCE",
        }:
            raise ValueError(
                f"Protection CT binding phase {binding.phase_or_sequence!r} "
                "has no canonical MeasurementChannel phase mapping."
            )
        if channel_phase != expected_phase:
            raise ValueError(
                f"Protection CT binding phase {binding.phase_or_sequence!r} "
                f"does not match MeasurementChannel phase {channel_phase!r}."
            )

    def convert_physical_conductor_ct_sample(
        self,
        *,
        scenario_id: str,
        binding: ProtectionMeasurementBinding,
        result: ShortCircuitResult,
        instrument: Any,
        channel: MeasurementChannel,
        ct_association: CTMeasurementAssociation,
        conductor_id: str,
        positive_current_direction: str,
    ) -> ProtectionScenarioMeasurementSample:
        """Convert a phase-isolated physical conductor CT sample."""
        return self._convert_physical_conductor_ct_sample(
            scenario_id=scenario_id, binding=binding, result=result,
            instrument=instrument, channel=channel, ct_association=ct_association,
            conductor_id=conductor_id,
            positive_current_direction=positive_current_direction,
        )

    def _convert_physical_conductor_ct_sample(
        self,
        *,
        scenario_id: str,
        binding: ProtectionMeasurementBinding,
        result: ShortCircuitResult,
        instrument: Any,
        channel: MeasurementChannel,
        ct_association: CTMeasurementAssociation,
        conductor_id: str,
        positive_current_direction: str,
        _cbct_member_token: object | None = None,
    ) -> ProtectionScenarioMeasurementSample:
        """Internal converter; CBCT bypass is reserved for validated aggregation."""
        if not isinstance(binding, ProtectionMeasurementBinding):
            raise TypeError("binding must be a ProtectionMeasurementBinding.")
        if not isinstance(result, ShortCircuitResult):
            raise TypeError("result must be a ShortCircuitResult.")
        if not isinstance(channel, MeasurementChannel):
            raise TypeError("channel must be a MeasurementChannel.")
        if not isinstance(ct_association, CTMeasurementAssociation):
            raise TypeError("ct_association must be a CTMeasurementAssociation.")
        if not result.success or result.status.value != "COMPLETE":
            raise ValueError("Physical conductor CT samples require a complete successful short-circuit result.")
        if result.provenance.get("calculation_domain") != "PHASE_DOMAIN":
            raise ValueError("Physical conductor CT samples require an explicitly identified PHASE_DOMAIN result.")
        if result.conductor_current_status is not ContributionStatus.COMPLETE:
            raise ValueError("Neutral CT/CBCT execution requires COMPLETE physical conductor-current coverage.")
        result_revision = result.provenance.get("topology_revision")
        if (
            isinstance(result_revision, bool)
            or not isinstance(result_revision, int)
            or result_revision < 0
            or ct_association.topology_revision != result_revision
        ):
            raise ValueError(
                "CT primary association topology revision does not match the solved "
                "phase-domain conductor-current result."
            )
        result_project = result.provenance.get("project_id")
        if not isinstance(result_project, str) or not result_project.strip():
            raise ValueError("Phase-domain conductor-current result lacks project provenance.")
        result_generation = result.provenance.get("activation_generation")
        if (
            isinstance(result_generation, bool)
            or not isinstance(result_generation, int)
            or result_generation < 1
        ):
            raise ValueError("Phase-domain conductor-current result lacks valid activation provenance.")
        if binding.measurement_type.strip().lower() != "current":
            raise ValueError("Physical conductor adapter only accepts current bindings.")
        if binding.instrument_id != getattr(instrument, "id", None):
            raise ValueError("Binding instrument identity does not match the supplied CT.")
        if binding.channel_id != channel.id:
            raise ValueError("Binding channel identity does not match the supplied MeasurementChannel.")
        self._validate_phase_channel(binding, channel, cbct_member_token=_cbct_member_token)
        endpoint = binding.source_endpoint_reference
        if not isinstance(endpoint, EndpointReference) or not endpoint.is_terminal:
            raise ValueError("Physical conductor CT requires an explicit equipment-terminal endpoint.")
        if endpoint.object_id != binding.source_equipment_id:
            raise ValueError("Physical conductor CT endpoint must identify the configured source equipment.")
        if not endpoint.terminal_role or any(ch.isspace() for ch in endpoint.terminal_role):
            raise ValueError("Physical conductor CT endpoint must use a canonical terminal role.")
        if not isinstance(conductor_id, str) or not conductor_id.strip():
            raise ValueError("conductor_id must be explicit.")
        conductor_id = conductor_id.strip()
        expected_quantity = f"conductor_currents.{conductor_id}"
        if binding.result_quantity != expected_quantity:
            raise ValueError("Binding result_quantity must exactly identify the configured physical conductor record.")
        record_key = f"{endpoint.object_id}:{endpoint.terminal_role}:{conductor_id}"
        try:
            record = result.conductor_currents[record_key]
        except KeyError as exc:
            raise ValueError(f"Short-circuit result has no physical conductor-current record {record_key!r}.") from exc
        if record.phase_or_sequence != binding.phase_or_sequence.strip().upper():
            raise ValueError("Binding conductor role does not match the physical current record.")
        if record.equipment_id != endpoint.object_id or record.terminal_role != endpoint.terminal_role:
            raise ValueError("Physical current record identity does not match the configured terminal.")
        ct_side = ct_association.locate_measurement_endpoint(endpoint)
        ct_terminal = ct_association.p1_terminal_reference if ct_side == "P1_SIDE" else ct_association.p2_terminal_reference
        context = PreparedMeasurementContext(
            source_id=ct_association.ct_id,
            source_terminal=ct_terminal,
            bus_id=record.bus_id,
            electrical_side=ct_side,
            quantity=result,
        )
        value = self._generation.convert_short_circuit_conductor_current(
            context,
            instrument,
            channel,
            equipment_terminal_reference=endpoint,
            conductor_current=record,
            positive_current_direction=positive_current_direction,
            ct_association=ct_association,
        )
        ratio = float(getattr(instrument, "ratio"))
        if not isfinite(ratio) or ratio <= 0.0 or abs(ratio - binding.instrument_ratio) > max(1e-9, ratio * 1e-9):
            raise ValueError("Configured binding ratio does not match the authoritative CT ratio.")
        ct_polarity = getattr(getattr(instrument, "polarity", None), "value", getattr(instrument, "polarity", None))
        if ct_polarity not in {"P1_P2", "P2_P1"}:
            raise ValueError(f"Unsupported authoritative CT polarity {ct_polarity!r}.")
        provenance = {
            "project_id": result.provenance.get("project_id"),
            "activation_generation": result.provenance.get("activation_generation"),
            "topology_revision": result.provenance.get("topology_revision"),
            "calculation_domain": result.provenance.get("calculation_domain"),
            "fault_bus_id": result.fault_bus_id,
            "equipment_id": endpoint.object_id,
            "equipment_terminal_role": endpoint.terminal_role,
            "conductor_id": conductor_id,
            "conductor_role": record.phase_or_sequence,
            "physical_node_id": record.provenance.get("physical_node_id"),
            "conductor_current_reference_direction": record.reference_direction,
            "conductor_current_units": record.current_units,
            "terminal_current_reference_direction": record.reference_direction,
            "current_units": record.current_units,
            "conductor_current_a": record.provenance.get("current_a"),
            "measurement_bus_id": record.bus_id,
            "ct_id": ct_association.ct_id,
            "ct_primary_side": ct_side,
            "ct_topology_revision": ct_association.topology_revision,
            "instrument_ratio": ratio,
            "ct_physical_polarity": ct_polarity,
            "ct_positive_current_direction": ct_association.positive_current_direction,
            "positive_current_direction": positive_current_direction,
        }
        measurement_point_id = binding.metadata.get("measurement_point_id")
        residual_source_mode = binding.metadata.get("residual_source_mode")
        if measurement_point_id is not None:
            provenance["measurement_point_id"] = measurement_point_id
        if residual_source_mode is not None:
            provenance["residual_source_mode"] = residual_source_mode
        basis_id = f"CT_SECONDARY_A:v2:{ct_association.ct_id}:{channel.id}:{ratio:.12g}:{ct_polarity}:{ct_side}:{ct_association.positive_current_direction}"
        return ProtectionScenarioMeasurementSample(
            scenario_id=scenario_id,
            binding_id=binding.binding_id,
            protection_element_id=binding.protection_element_id,
            relay_input_id=binding.relay_input_id,
            channel_id=channel.id,
            instrument_id=ct_association.ct_id,
            quantity_key=expected_quantity,
            phase_or_sequence=binding.phase_or_sequence,
            value=complex(value),
            unit="A",
            reference_basis_id=basis_id,
            provenance=provenance,
        )

    def convert_neutral_ct_sample(
        self,
        *,
        scenario_id: str,
        binding: ProtectionMeasurementBinding,
        result: ShortCircuitResult,
        instrument: Any,
        channel: MeasurementChannel,
        ct_association: CTMeasurementAssociation,
        construction: Any,
    ) -> ProtectionScenarioMeasurementSample:
        """Execute a direct Neutral CT from its configured physical neutral node."""
        endpoint = binding.source_endpoint_reference
        if construction.equipment_id != binding.source_equipment_id or construction.terminal_role != endpoint.terminal_role:
            raise ValueError("Neutral CT construction equipment/terminal does not match its measurement binding.")
        sample = self.convert_physical_conductor_ct_sample(
            scenario_id=scenario_id, binding=binding, result=result, instrument=instrument,
            channel=channel, ct_association=ct_association,
            conductor_id=construction.conductor_id,
            positive_current_direction=construction.positive_current_direction,
        )
        if sample.phase_or_sequence.strip().upper() != "N":
            raise ValueError("Neutral CT construction must resolve to an N conductor-current record.")
        if sample.provenance.get("physical_node_id") != construction.neutral_node_id:
            raise ValueError("Configured neutral_node_id does not match the solved physical conductor node.")
        provenance = dict(sample.provenance)
        point = binding.metadata.get("measurement_point_id")
        if not isinstance(point, str) or not point.strip():
            raise ValueError("Direct Neutral CT binding requires an explicit measurement_point_id.")
        provenance.update({
            "residual_source_mode": "NEUTRAL_CT",
            "measurement_point_id": point.strip(),
            "neutral_node_id": construction.neutral_node_id,
        })
        return ProtectionScenarioMeasurementSample(
            scenario_id=sample.scenario_id, binding_id=sample.binding_id,
            protection_element_id=sample.protection_element_id, relay_input_id=sample.relay_input_id,
            channel_id=sample.channel_id, instrument_id=sample.instrument_id,
            quantity_key=sample.quantity_key, phase_or_sequence="N", value=sample.value,
            unit=sample.unit, reference_basis_id=sample.reference_basis_id, provenance=provenance,
        )

    def convert_cbct_window_sample(
        self,
        *,
        scenario_id: str,
        binding: ProtectionMeasurementBinding,
        result: ShortCircuitResult,
        instrument: Any,
        channel: MeasurementChannel,
        ct_association: CTMeasurementAssociation,
        construction: Any,
    ) -> ProtectionScenarioMeasurementSample:
        """Sum only the explicitly enclosed, co-terminal CBCT conductor records."""
        conductors = tuple(getattr(construction, "conductors", ()))
        if not conductors or not getattr(construction, "window_id", None):
            raise ValueError("CBCT requires an explicit physical window and conductor membership.")
        if binding.result_quantity != f"conductor_currents.CBCT:{construction.window_id}":
            raise ValueError("CBCT binding result_quantity must identify its exact physical window.")
        endpoint = binding.source_endpoint_reference
        if not endpoint.is_terminal:
            raise ValueError("CBCT measurement binding must identify one equipment terminal.")
        if any(item.equipment_id != endpoint.object_id or item.terminal_role != endpoint.terminal_role for item in conductors):
            raise ValueError("Every CBCT enclosed conductor must belong to the same configured equipment terminal.")
        samples = []
        for item in conductors:
            member_binding = replace(
                binding,
                phase_or_sequence=item.phase_or_sequence,
                result_quantity=f"conductor_currents.{item.conductor_id}",
            )
            samples.append(self._convert_physical_conductor_ct_sample(
                scenario_id=scenario_id, binding=member_binding, result=result,
                instrument=instrument, channel=channel, ct_association=ct_association,
                conductor_id=item.conductor_id,
                positive_current_direction=item.positive_current_direction,
                _cbct_member_token=_CBCT_MEMBER_CONVERSION_TOKEN,
            ))
        if len({(x.provenance.get("topology_revision"), x.provenance.get("measurement_bus_id")) for x in samples}) != 1:
            raise ValueError("CBCT enclosed conductor records do not share one topology revision and measurement Bus.")
        point = binding.metadata.get("measurement_point_id")
        if not isinstance(point, str) or not point.strip():
            raise ValueError("CBCT binding requires an explicit measurement_point_id.")
        provenance = dict(samples[0].provenance)
        provenance.update({
            "residual_source_mode": "CBCT",
            "measurement_point_id": point.strip(),
            "cbct_window_id": construction.window_id,
            "cbct_enclosed_conductor_ids": tuple(item.conductor_id for item in conductors),
            "cbct_neutral_included": construction.neutral_included,
            "cbct_member_provenance": tuple(dict(sample.provenance) for sample in samples),
        })
        return ProtectionScenarioMeasurementSample(
            scenario_id=scenario_id, binding_id=binding.binding_id,
            protection_element_id=binding.protection_element_id, relay_input_id=binding.relay_input_id,
            channel_id=channel.id, instrument_id=ct_association.ct_id,
            quantity_key=f"conductor_currents.CBCT:{construction.window_id}",
            phase_or_sequence="RESIDUAL",
            value=complex(sum((sample.value for sample in samples), 0j)),
            unit="A", reference_basis_id=samples[0].reference_basis_id, provenance=provenance,
        )

    def convert_terminal_ct_sample(
        self,
        *,
        scenario_id: str,
        binding: ProtectionMeasurementBinding,
        result: ShortCircuitResult,
        instrument: Any,
        channel: MeasurementChannel,
        ct_association: CTMeasurementAssociation,
    ) -> ProtectionScenarioMeasurementSample:
        """Convert the exact configured equipment-terminal current without channel mutation."""
        if not isinstance(binding, ProtectionMeasurementBinding):
            raise TypeError("binding must be a ProtectionMeasurementBinding.")
        if not isinstance(result, ShortCircuitResult):
            raise TypeError("result must be a ShortCircuitResult.")
        if not isinstance(channel, MeasurementChannel):
            raise TypeError("channel must be a MeasurementChannel.")
        if not isinstance(ct_association, CTMeasurementAssociation):
            raise TypeError("ct_association must be a CTMeasurementAssociation.")
        if binding.measurement_type.strip().lower() != "current":
            raise ValueError("Terminal-current adapter only accepts current bindings.")
        if binding.instrument_id != getattr(instrument, "id", None):
            raise ValueError("Binding instrument identity does not match the supplied CT.")
        if binding.channel_id != channel.id:
            raise ValueError("Binding channel identity does not match the supplied MeasurementChannel.")
        endpoint = binding.source_endpoint_reference
        if not isinstance(endpoint, EndpointReference) or not endpoint.is_terminal:
            raise ValueError("This adapter requires an explicit equipment-terminal endpoint; Bus attachments are not terminal-current records.")
        if endpoint.object_id != binding.source_equipment_id:
            raise ValueError("Configured terminal endpoint does not match the source equipment identity.")
        parts = binding.result_quantity.split(".", 1)
        if len(parts) != 2 or parts[0] not in {"phase_currents", "sequence_currents"}:
            raise ValueError("Binding result_quantity must name an explicit phase_currents or sequence_currents member.")
        phase_member = {
            "A": "Ia", "B": "Ib", "C": "Ic",
            "POSITIVE_SEQUENCE": "I1",
            "NEGATIVE_SEQUENCE": "I2",
            "ZERO_SEQUENCE": "I0",
        }.get(binding.phase_or_sequence.strip().upper(), binding.phase_or_sequence)
        if parts[1] != phase_member:
            raise ValueError("Binding phase_or_sequence does not map to its result_quantity member.")
        ct_side = ct_association.locate_measurement_endpoint(endpoint)
        ct_terminal = ct_association.p1_terminal_reference if ct_side == "P1_SIDE" else ct_association.p2_terminal_reference
        terminal_key = f"{endpoint.object_id}:{endpoint.terminal_role}"
        try:
            terminal = result.terminal_currents[terminal_key]
        except KeyError as exc:
            raise ValueError(f"Short-circuit result has no terminal-current record for {terminal_key!r}.") from exc
        context = PreparedMeasurementContext(
            source_id=ct_association.ct_id,
            source_terminal=ct_terminal,
            bus_id=terminal.bus_id,
            electrical_side=ct_side,
            quantity=result,
        )
        value = self._generation.convert_short_circuit_terminal_current(
            context, instrument, channel,
            equipment_terminal_reference=endpoint,
            quantity_key=binding.result_quantity,
            ct_association=ct_association,
        )
        ratio = float(getattr(instrument, "ratio"))
        if not isfinite(ratio) or ratio <= 0.0 or abs(ratio - binding.instrument_ratio) > max(1e-9, ratio * 1e-9):
            raise ValueError("Configured binding ratio does not match the authoritative CT ratio.")
        provenance = {
            "project_id": result.provenance.get("project_id"),
            "activation_generation": result.provenance.get("activation_generation"),
            "topology_revision": result.provenance.get("topology_revision"),
            "fault_bus_id": result.fault_bus_id,
            "equipment_id": endpoint.object_id,
            "equipment_type": terminal.equipment_type,
            "equipment_terminal_role": endpoint.terminal_role,
            "terminal_current_reference_direction": terminal.reference_direction,
            "measurement_bus_id": terminal.bus_id,
            "ct_id": ct_association.ct_id,
            "ct_primary_side": ct_side,
            "ct_topology_revision": ct_association.topology_revision,
            "current_units": result.provenance.get("current_units"),
            "base_mva": result.provenance.get("base_mva"),
            "bus_voltage_base_kv": result.provenance.get("bus_voltage_bases_kv", {}).get(terminal.bus_id),
            "instrument_ratio": ratio,
            "ct_positive_current_direction": ct_association.positive_current_direction,
            "ct_physical_polarity": getattr(getattr(instrument, "polarity", None), "value", getattr(instrument, "polarity", None)),
            "terminal_sequence_provenance": dict(terminal.sequence_provenance),
        }
        # Residual-current mode and measurement point are persisted binding
        # declarations, never inferred from CT location or channel phase.
        for metadata_key in ("measurement_point_id", "residual_source_mode"):
            declared = binding.metadata.get(metadata_key)
            if declared is not None:
                provenance[metadata_key] = declared
        ct_polarity = getattr(getattr(instrument, "polarity", None), "value", getattr(instrument, "polarity", None))
        if ct_polarity not in {"P1_P2", "P2_P1"}:
            raise ValueError(f"Unsupported authoritative CT polarity {ct_polarity!r}.")
        basis_id = f"CT_SECONDARY_A:v2:{ct_association.ct_id}:{channel.id}:{ratio:.12g}:{ct_polarity}:{ct_side}:{ct_association.positive_current_direction}"
        return ProtectionScenarioMeasurementSample(
            scenario_id=scenario_id, binding_id=binding.binding_id,
            protection_element_id=binding.protection_element_id,
            relay_input_id=binding.relay_input_id, channel_id=channel.id,
            instrument_id=ct_association.ct_id, quantity_key=binding.result_quantity,
            phase_or_sequence=binding.phase_or_sequence, value=complex(value),
            unit="A", reference_basis_id=basis_id, provenance=provenance,
        )
    def convert_branch_ct_sample(
        self,
        *,
        scenario_id: str,
        binding: ProtectionMeasurementBinding,
        result: ShortCircuitResult,
        instrument: Any,
        channel: MeasurementChannel,
        ct_association: CTMeasurementAssociation,
    ) -> ProtectionScenarioMeasurementSample:
        """Convert one configured phase/sequence member without channel mutation."""
        if not isinstance(binding, ProtectionMeasurementBinding):
            raise TypeError("binding must be a ProtectionMeasurementBinding.")
        if not isinstance(result, ShortCircuitResult):
            raise TypeError("result must be a ShortCircuitResult.")
        if result.status.value != "COMPLETE" or not result.success:
            raise ValueError("Only a complete successful short-circuit result can feed a scenario sample.")
        if result.contribution_status is not ContributionStatus.COMPLETE:
            raise ValueError("Incomplete short-circuit contributions cannot feed protection samples.")
        if not isinstance(ct_association, CTMeasurementAssociation):
            raise TypeError("ct_association must be a CTMeasurementAssociation.")
        if not isinstance(channel, MeasurementChannel):
            raise TypeError("channel must be a MeasurementChannel.")
        if binding.measurement_type.strip().lower() != "current":
            raise ValueError("This adapter only accepts current measurement bindings.")
        if binding.instrument_id != getattr(instrument, "id", None):
            raise ValueError("Binding instrument identity does not match the supplied CT.")
        if binding.channel_id != channel.id:
            raise ValueError("Binding channel identity does not match the supplied MeasurementChannel.")
        if binding.source_equipment_id not in result.branch_currents:
            raise ValueError("Current adapter requires an explicit Branch contribution identity.")
        endpoint = binding.source_endpoint_reference
        if not isinstance(endpoint, EndpointReference) or not endpoint.is_terminal:
            raise ValueError("Branch CT measurement requires an explicit Branch terminal endpoint.")
        if endpoint.object_id != binding.source_equipment_id:
            raise ValueError("Branch terminal endpoint does not match the configured Branch identity.")
        side = binding.electrical_side.strip().lower()
        if side not in {"from", "to"} or endpoint.terminal_role != side.upper():
            raise ValueError("Branch CT binding must explicitly identify matching FROM or TO terminal side.")
        branch = result.branch_currents[binding.source_equipment_id]
        bus_id = branch.from_bus_id if side == "from" else branch.to_bus_id
        ct_side = ct_association.locate_measurement_endpoint(endpoint)
        ct_terminal = (
            ct_association.p1_terminal_reference
            if ct_side == "P1_SIDE"
            else ct_association.p2_terminal_reference
        )
        context = PreparedMeasurementContext(
            source_id=ct_association.ct_id,
            source_terminal=ct_terminal,
            bus_id=bus_id,
            electrical_side=side,
            quantity=result,
        )
        value = self._generation.convert_short_circuit_branch_current(
            context,
            instrument,
            channel,
            branch_id=binding.source_equipment_id,
            branch_terminal_reference=endpoint,
            quantity_key=binding.result_quantity,
            ct_association=ct_association,
        )
        quantity_parts = binding.result_quantity.split(".", 1)
        if len(quantity_parts) != 2 or quantity_parts[0] not in {"phase_currents", "sequence_currents"}:
            raise ValueError("Binding result_quantity must explicitly name a phase_currents or sequence_currents member.")
        phase_member = {
            "A": "Ia", "B": "Ib", "C": "Ic",
            "POSITIVE_SEQUENCE": "I1",
            "NEGATIVE_SEQUENCE": "I2",
            "ZERO_SEQUENCE": "I0",
        }.get(binding.phase_or_sequence.strip().upper(), binding.phase_or_sequence)
        if quantity_parts[1] != phase_member:
            raise ValueError("Binding phase_or_sequence does not map to its explicit result_quantity member.")
        ratio = float(getattr(instrument, "ratio"))
        if not isfinite(ratio) or ratio <= 0.0 or abs(ratio - binding.instrument_ratio) > max(1e-9, ratio * 1e-9):
            raise ValueError("Configured binding ratio does not match the authoritative CT ratio.")
        provenance = {
            "project_id": result.provenance.get("project_id"),
            "activation_generation": result.provenance.get("activation_generation"),
            "topology_revision": result.provenance.get("topology_revision"),
            "fault_bus_id": result.fault_bus_id,
            "branch_id": binding.source_equipment_id,
            "branch_side": side,
            "measurement_bus_id": bus_id,
            "ct_id": ct_association.ct_id,
            "ct_primary_side": ct_side,
            "ct_topology_revision": ct_association.topology_revision,
            "current_units": result.provenance.get("current_units"),
            "base_mva": result.provenance.get("base_mva"),
            "bus_voltage_base_kv": result.provenance.get("bus_voltage_bases_kv", {}).get(bus_id),
            "instrument_ratio": ratio,
            "ct_positive_current_direction": ct_association.positive_current_direction,
        }
        ct_polarity = getattr(getattr(instrument, "polarity", None), "value", getattr(instrument, "polarity", None))
        if ct_polarity not in {"P1_P2", "P2_P1"}:
            raise ValueError(f"Unsupported authoritative CT polarity {ct_polarity!r}.")
        basis_id = f"CT_SECONDARY_A:v2:{ct_association.ct_id}:{channel.id}:{ratio:.12g}:{ct_polarity}:{ct_side}:{ct_association.positive_current_direction}"
        return ProtectionScenarioMeasurementSample(
            scenario_id=scenario_id,
            binding_id=binding.binding_id,
            protection_element_id=binding.protection_element_id,
            relay_input_id=binding.relay_input_id,
            channel_id=channel.id,
            instrument_id=ct_association.ct_id,
            quantity_key=binding.result_quantity,
            phase_or_sequence=binding.phase_or_sequence,
            value=complex(value),
            unit="A",
            reference_basis_id=basis_id,
            provenance=provenance,
        )


__all__ = [
    "ProtectionScenarioMeasurementSample",
    "ProtectionScenarioVoltagePhasorSample",
    "ProtectionScenarioMeasurementAdapter",
]
