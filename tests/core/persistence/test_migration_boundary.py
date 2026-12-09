"""Regression contracts for explicit electrical migration."""

import pytest

from core.persistence.migration import (
    AmbiguousElectricalDataError,
    LegacyElectricalDataMigration,
)


def test_legacy_cable_requires_explicit_units():
    with pytest.raises(AmbiguousElectricalDataError, match="impedance_units"):
        LegacyElectricalDataMigration().migrate(
            "cable", {"r": 0.01, "x": 0.02, "b": 0.0}
        )


def test_legacy_transformer_requires_explicit_impedance_basis():
    with pytest.raises(AmbiguousElectricalDataError, match="impedance_basis"):
        LegacyElectricalDataMigration().migrate(
            "transformer", {"r": 0.01, "x": 0.08}
        )


def test_explicit_legacy_representation_is_detached_without_interpretation():
    payload = {"r": 0.01, "x": 0.02, "b": 0.0, "impedance_units": "pu"}
    result = LegacyElectricalDataMigration().migrate("cable", payload)

    payload["r"] = 99.0
    assert result.values["r"] == 0.01
    assert result.values["impedance_units"] == "pu"
    assert result.migrated is True


from core.persistence.migration import ProjectPersistenceMigration


def test_project_schema_11_migrates_empty_sampling_filter_inventory():
    migrated = ProjectPersistenceMigration().migrate_project({
        "schema": 11, "project": {"project_id": "P-001", "name": "Legacy"},
        "network": {"schema": 1, "elements": [], "connectivity": {
            "schema": 4, "simple_wires": [], "junctions": [],
            "phase_domain_nodes": [], "phase_domain_connections": [],
        }},
        "presentations": {"schema": 1, "documents": [], "active_document_id": None},
        "dynamic_models": [], "measurement": {"channels": []}, "study_cases": [],
        "instrumentation_wiring": {"schema": 4, "cables": [], "cores": [], "panel_wires": [],
            "signals": [], "signal_bindings": [], "tag_policy": [], "connection_hops": []},
        "temperature_instruments": {"schema": 1, "instruments": [], "interfaces": [], "alarm_trip_bindings": []},
        "configuration_reviews": [], "acquisition_profiles": {"schema": 1, "profiles": []},
    })
    assert migrated["schema"] == 12
    assert migrated["sampling_filter_profiles"] == {"schema": 1, "bindings": []}
