from types import SimpleNamespace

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
from core.model.transformer import Transformer


class _Network:
    def __init__(self, equipment):
        self._equipment = dict(equipment)

    def get_by_identity(self, equipment_id):
        try:
            return self._equipment[equipment_id]
        except KeyError:
            raise KeyError(equipment_id) from None


def _collection(*, equipment_type="transformer", winding_id=None, phase="A"):
    interface = MeasurementSourceInterface(
        interface_id="secondary-a",
        quantity="voltage",
        unit="V",
        signal_kind="analog",
        phase=phase,
        winding_id=winding_id,
    )
    source = PhysicalMeasurementSource(
        source_id="PT-1",
        source_family="voltage_transformer",
        interfaces=(interface,),
    )
    installation = MeasurementSourceInstallation(
        installation_id="PT-1-HV",
        source_id="PT-1",
        interface_id="secondary-a",
        monitored_equipment_id="TX-1",
        monitored_equipment_type=equipment_type,
        monitored_point_id=winding_id or "voltage-measurement-point",
    )
    return ProjectInstrumentationCollection(
        project_id="project-1",
        sources=(source,),
        installations=(installation,),
    )


def _transformer(*, hv_connection="DELTA", lv_connection="WYE_UNGROUNDED"):
    return Transformer(
        "TX-1",
        impedance_basis="pu",
        impedance_base_mva=100.0,
        impedance_base_voltage_kv=11.0,
        hv_winding_connection=hv_connection,
        lv_winding_connection=lv_connection,
        hv_phase_roles=("A", "B", "C"),
        lv_phase_roles=("A", "B", "C"),
    )


def test_missing_monitored_equipment_is_rejected():
    with pytest.raises(ValueError, match="missing monitored equipment"):
        validate_instrumentation_targets(
            _collection(),
            _Network({}),
        )


def test_monitored_equipment_type_mismatch_is_rejected():
    with pytest.raises(ValueError, match="expects monitored equipment type"):
        validate_instrumentation_targets(
            _collection(equipment_type="transformer"),
            _Network({"TX-1": SimpleNamespace(element_type="BUS")}),
        )


def test_winding_association_is_transformer_only():
    with pytest.raises(ValueError, match="must monitor Core Transformer"):
        validate_instrumentation_targets(
            _collection(equipment_type="bus", winding_id="HV"),
            _Network({"TX-1": SimpleNamespace(element_type="BUS")}),
        )


@pytest.mark.parametrize("winding_id", ("HV", "LV"))
def test_explicit_transformer_winding_identity_and_phase_are_accepted(winding_id):
    validate_instrumentation_targets(
        _collection(winding_id=winding_id, phase="A"),
        _Network({"TX-1": _transformer()}),
    )


def test_undeclared_tertiary_winding_identity_fails_closed():
    with pytest.raises(ValueError, match="does not declare canonical winding 'T'"):
        validate_instrumentation_targets(
            _collection(winding_id="T"),
            _Network({"TX-1": _transformer()}),
        )


def test_winding_without_explicit_connection_cannot_be_commissioned():
    with pytest.raises(ValueError, match="has no explicit connection"):
        validate_instrumentation_targets(
            _collection(winding_id="HV"),
            _Network({"TX-1": _transformer(hv_connection=None)}),
        )


def test_interface_phase_must_exist_on_declared_winding():
    with pytest.raises(ValueError, match="is not declared on transformer winding 'HV'"):
        validate_instrumentation_targets(
            _collection(winding_id="HV", phase="N"),
            _Network({"TX-1": _transformer()}),
        )
