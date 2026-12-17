from __future__ import annotations

import json

from core.application.study_result_export import StudyResultExportService


def _rows(payload):
    document = {
        "execution_source": "ARCHIVE",
        "provenance": {"freshness": "ARCHIVED"},
        "metadata": {},
        "result": payload,
    }
    return list(StudyResultExportService._csv_rows(document))


def test_protection_csv_preserves_scenario_without_measurement_evidence():
    rows = _rows({
        "fault_scenarios": [{
            "scenario_id": "fault-empty",
            "configuration": {"fault_bus_id": "BUS-1", "fault_type": "three_phase"},
            "short_circuit_result": {"status": "failed", "success": False},
            "relay_evaluation_completed": False,
            "measurement_samples": [],
            "execution": {"decisions": [], "diagnostics": ["No valid measurement sample"]},
            "coordination_diagnostics": [],
            "transient_coordination_diagnostics": [],
            "coordination_report": None,
            "transient_coordination_report": None,
        }]
    })

    scenario = next(row for row in rows if row[0] == "protection_scenario")
    details = json.loads(scenario[2])
    assert scenario[1] == "fault-empty"
    assert details["measurement_sample_count"] == 0
    assert details["short_circuit_success"] is False
    assert any(row[0] == "protection_diagnostic" for row in rows)
    assert not any(row[0] == "protection_measurement_provenance" for row in rows)


def test_protection_csv_exports_sample_identity_and_each_provenance_field():
    rows = _rows({
        "fault_scenarios": [{
            "scenario_id": "fault-02",
            "configuration": {"fault_bus_id": "BUS-2", "fault_type": "single_line_ground"},
            "short_circuit_result": {"status": "completed", "success": True},
            "relay_evaluation_completed": True,
            "measurement_samples": [{
                "$dataclass": "core.measurement.protection_scenario_measurement.ProtectionScenarioMeasurementSample",
                "fields": {
                    "scenario_id": "fault-02",
                    "binding_id": "binding-ct-1",
                    "protection_element_id": "relay-1",
                    "relay_input_id": "phase-a-current",
                    "channel_id": "channel-ct-1",
                    "instrument_id": "ct-1",
                    "quantity_key": "conductor_currents.phase-a",
                    "phase_or_sequence": "A",
                    "value": {"real": 125.0, "imaginary": -2.5},
                    "unit": "A",
                    "reference_basis_id": "CT_SECONDARY_A:ct-1:channel-ct-1:400",
                    "provenance": {
                        "project_id": "project-1",
                        "activation_generation": 3,
                        "topology_revision": 12,
                        "ct_primary_side": "P1_SIDE",
                    },
                },
            }],
            "execution": {"decisions": [], "diagnostics": []},
            "coordination_diagnostics": [],
            "transient_coordination_diagnostics": [],
            "coordination_report": None,
            "transient_coordination_report": None,
        }]
    })

    sample = next(row for row in rows if row[0] == "protection_measurement_sample")
    assert sample[1] == "fault-02:binding-ct-1"
    sample_details = json.loads(sample[2])
    assert sample_details["fields"]["channel_id"] == "channel-ct-1"
    assert sample_details["fields"]["value"] == {"real": 125.0, "imaginary": -2.5}
    assert sample_details["fields"]["reference_basis_id"] == "CT_SECONDARY_A:ct-1:channel-ct-1:400"

    provenance = {
        row[1].rsplit(":", 1)[-1]: json.loads(row[2])
        for row in rows
        if row[0] == "protection_measurement_provenance"
    }
    assert provenance == {
        "activation_generation": 3,
        "ct_primary_side": "P1_SIDE",
        "project_id": "project-1",
        "topology_revision": 12,
    }
