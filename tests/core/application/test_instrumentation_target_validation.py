from __future__ import annotations

import pytest

from core.application.instrumentation import (
    ProjectInstrumentationCollection,
    validate_instrumentation_targets,
)
from core.measurement.measurement_source import (
    MeasurementSourceInstallation,
    MeasurementSourceInterface,
    PhysicalMeasurementSource,
)
from core.model.bus import Bus
from core.model.transformer import Transformer, TransformerWindingConnection
from core.network.network import Network


def _collection(
    *,
    equipment_id: str = "bus-01",
    equipment_type: str = "bus",
    point_id: str = "bearing_drive_end",
    winding_id: str | None = None,
    phase: str | None = None,
) -> ProjectInstrumentationCollection:
    source = PhysicalMeasurementSource(
        source_id="sensor-01",
        source_family="temperature_sensor",
        interfaces=(
            MeasurementSourceInterface(
                interface_id="process_temperature",
                quantity="process_temperature",
                unit="degC",
                signal_kind="analog",
                phase=phase,
                winding_id=winding_id,
                minimum=-40.0,
                maximum=250.0,
            ),
        ),
    )
    installation = MeasurementSourceInstallation(
        installation_id="install-01",
        source_id="sensor-01",
        interface_id="process_temperature",
        monitored_equipment_id=equipment_id,
        monitored_equipment_type=equipment_type,
        monitored_point_id=point_id,
    )
    return ProjectInstrumentationCollection(
        project_id="project-01",
        sources=(source,),
        installations=(installation,),
    )


def _network(*equipment: object) -> Network:
    network = Network()
    for item in equipment:
        network.registry.add(item)
    return network


def _transformer(
    *,
    hv_connection: TransformerWindingConnection | None = TransformerWindingConnection.WYE_GROUNDED,
    lv_connection: TransformerWindingConnection | None = TransformerWindingConnection.DELTA,
    hv_phase_roles: tuple[str, ...] | None = ("A", "B", "C"),
) -> Transformer:
    return Transformer(
        id="transformer-01",
        impedance_basis="pu",
        impedance_base_mva=100.0,
        impedance_base_voltage_kv=11.0,
        hv_winding_connection=hv_connection,
        lv_winding_connection=lv_connection,
        hv_neutral_grounding_impedance_ohm=(
            0j if hv_connection is TransformerWindingConnection.WYE_GROUNDED else None
        ),
        hv_neutral_earth_return_impedance_ohm=(
            1.0 + 0j if hv_connection is TransformerWindingConnection.WYE_GROUNDED else None
        ),
        hv_phase_roles=hv_phase_roles,
        lv_phase_roles=("A", "B", "C"),
    )


def test_target_validation_rejects_missing_equipment():
    collection = _collection(equipment_id="missing-motor")

    with pytest.raises(ValueError, match="missing monitored equipment"):
        validate_instrumentation_targets(collection, Network())


def test_target_validation_rejects_equipment_type_mismatch():
    collection = _collection(equipment_id="transformer-01", equipment_type="motor")

    with pytest.raises(ValueError, match="expects monitored equipment type 'MOTOR', found 'TRANSFORMER'"):
        validate_instrumentation_targets(collection, _network(_transformer()))


def test_target_validation_accepts_matching_non_winding_equipment():
    collection = _collection()

    validate_instrumentation_targets(
        collection,
        _network(Bus(id="bus-01", nominal_voltage_kv=11.0)),
    )


def test_winding_target_rejects_non_transformer_equipment():
    collection = _collection(
        equipment_id="bus-01",
        equipment_type="bus",
        point_id="HV",
        winding_id="HV",
    )

    with pytest.raises(ValueError, match="must monitor Core Transformer"):
        validate_instrumentation_targets(
            collection,
            _network(Bus(id="bus-01", nominal_voltage_kv=11.0)),
        )


@pytest.mark.parametrize("winding_id", ["tertiary", "HV1", "hv"])
def test_winding_target_rejects_undeclared_or_noncanonical_winding_identity(winding_id: str):
    collection = _collection(
        equipment_id="transformer-01",
        equipment_type="transformer",
        point_id=winding_id,
        winding_id=winding_id,
    )

    with pytest.raises(ValueError, match="only canonical 'HV' and 'LV'"):
        validate_instrumentation_targets(collection, _network(_transformer()))


def test_winding_target_rejects_monitoring_point_identity_mismatch():
    collection = _collection(
        equipment_id="transformer-01",
        equipment_type="transformer",
        point_id="LV",
        winding_id="HV",
    )

    with pytest.raises(ValueError, match="does not match"):
        validate_instrumentation_targets(collection, _network(_transformer()))


def test_winding_target_rejects_missing_explicit_winding_connection():
    collection = _collection(
        equipment_id="transformer-01",
        equipment_type="transformer",
        point_id="HV",
        winding_id="HV",
    )

    with pytest.raises(ValueError, match="no explicit connection"):
        validate_instrumentation_targets(
            collection,
            _network(_transformer(hv_connection=None)),
        )


def test_winding_target_rejects_phase_without_explicit_phase_roles():
    collection = _collection(
        equipment_id="transformer-01",
        equipment_type="transformer",
        point_id="HV",
        winding_id="HV",
        phase="A",
    )

    with pytest.raises(ValueError, match="no explicit phase-role inventory"):
        validate_instrumentation_targets(
            collection,
            _network(_transformer(hv_phase_roles=None)),
        )


def test_winding_target_rejects_phase_not_declared_by_winding():
    collection = _collection(
        equipment_id="transformer-01",
        equipment_type="transformer",
        point_id="HV",
        winding_id="HV",
        phase="N",
    )

    with pytest.raises(ValueError, match="phase 'N' is not declared"):
        validate_instrumentation_targets(collection, _network(_transformer()))


def test_winding_target_accepts_declared_hv_identity_connection_and_phase():
    collection = _collection(
        equipment_id="transformer-01",
        equipment_type="transformer",
        point_id="HV",
        winding_id="HV",
        phase="A",
    )

    validate_instrumentation_targets(collection, _network(_transformer()))

def test_winding_target_accepts_declared_lv_identity_connection_and_phase():
    collection = _collection(
        equipment_id="transformer-01",
        equipment_type="transformer",
        point_id="LV",
        winding_id="LV",
        phase="B",
    )

    validate_instrumentation_targets(collection, _network(_transformer()))
