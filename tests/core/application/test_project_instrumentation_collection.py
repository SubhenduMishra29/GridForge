import pytest

from core.application.instrumentation import ProjectInstrumentationCollection
from core.measurement.measurement_source import (
    MeasurementSourceInstallation,
    MeasurementSourceInterface,
    PhysicalMeasurementSource,
)


def _collection():
    source = PhysicalMeasurementSource(
        source_id="sensor-01",
        source_family="temperature_sensor",
        interfaces=(
            MeasurementSourceInterface(
                interface_id="process_temperature",
                quantity="process_temperature",
                unit="degC",
                signal_kind="analog",
                minimum=-40.0,
                maximum=250.0,
            ),
        ),
    )
    installation = MeasurementSourceInstallation(
        installation_id="install-01",
        source_id="sensor-01",
        interface_id="process_temperature",
        monitored_equipment_id="motor-01",
        monitored_equipment_type="motor",
        monitored_point_id="bearing_drive_end",
    )
    return ProjectInstrumentationCollection(
        project_id="project-01",
        sources=(source,),
        installations=(installation,),
    )


def test_project_instrumentation_collection_round_trips_canonical_mapping():
    collection = _collection()

    restored = ProjectInstrumentationCollection.from_mapping(
        collection.to_mapping(),
        project_id="project-01",
    )

    assert restored == collection
    assert restored.source("sensor-01").interface("process_temperature").unit == "degC"


def test_project_instrumentation_collection_rejects_cross_project_mapping():
    with pytest.raises(ValueError, match="different project"):
        ProjectInstrumentationCollection.from_mapping(
            _collection().to_mapping(),
            project_id="another-project",
        )


def test_project_instrumentation_collection_rejects_duplicate_installation_identity():
    collection = _collection()
    with pytest.raises(ValueError, match="duplicate installation"):
        ProjectInstrumentationCollection(
            project_id=collection.project_id,
            sources=collection.sources,
            installations=(
                collection.installations[0],
                collection.installations[0],
            ),
        )
