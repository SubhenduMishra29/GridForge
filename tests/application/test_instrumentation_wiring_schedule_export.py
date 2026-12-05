import csv
import io

from core.application.instrumentation_wiring_schedule_export import (
    export_instrumentation_wiring_schedules,
)
from core.application.read_models import InstrumentationWiringSchedulesReadModel


def test_export_writes_all_schedules_with_stable_headers_even_when_empty():
    schedules = InstrumentationWiringSchedulesReadModel(
        project_id="project-1",
        activation_generation=4,
    )

    exports = export_instrumentation_wiring_schedules(schedules)

    assert set(exports) == {
        "cable_schedule.csv",
        "core_schedule.csv",
        "terminal_block_schedule.csv",
        "ct_secondary_circuit_schedule.csv",
        "endpoint_reconciliation_schedule.csv",
        "voltage_transformer_secondary_schedule.csv",
        "interconnection_schedule.csv",
        "point_to_point_schedule.csv",
        "instrument_loop_schedule.csv",
        "schedule_export_report.csv",
    }
    for filename, document in exports.items():
        rows = list(csv.DictReader(io.StringIO(document)))
        assert rows == []
        assert document.startswith("project_id,activation_generation,")


def test_export_preserves_nested_routes_and_unresolved_diagnostics():
    schedules = InstrumentationWiringSchedulesReadModel(
        project_id="project-2",
        activation_generation=9,
        ct_secondary_circuit_schedule=(
            {
                "circuit_id": "CTSEC-1",
                "ct_id": "CT-1",
                "phase": "A",
                "secondary_state": "OPEN",
                "s1_route": ({"carrier_id": "CORE-1", "carrier_kind": "CABLE_CORE"},),
                "s2_route": (),
                "shorting_link": {"accessory_id": "LINK-1", "state": "CLOSED"},
            },
        ),
        endpoint_reconciliation_schedule=(
            {
                "binding_id": "ENDPOINT-1",
                "signal_id": "ORPHAN-SIGNAL",
                "endpoint_kind": "PROTECTION_INPUT",
                "endpoint_id": "RELAY-IN-1",
                "owner_id": "RELAY-1",
                "port": "I_A",
                "status": "AMBIGUOUS",
                "diagnostics": ("SIGNAL_DEFINITION_MISSING", "MULTIPLE_PHYSICAL_ROUTES"),
                "carrier_ids": ("CORE-1", "CORE-2"),
            },
        ),
        instrument_loop_schedule=(
            {
                "signal_id": "SIG-1",
                "signal_tag": "I_A",
                "resolution_status": "UNRESOLVED",
                "diagnostics": ("NO_ACTIVE_SINK", "AMBIGUOUS_ROUTE"),
            },
        ),
    )

    exports = export_instrumentation_wiring_schedules(schedules)
    ct_rows = list(csv.DictReader(io.StringIO(exports["ct_secondary_circuit_schedule.csv"])))
    loop_rows = list(csv.DictReader(io.StringIO(exports["instrument_loop_schedule.csv"])))

    assert ct_rows[0]["project_id"] == "project-2"
    assert ct_rows[0]["activation_generation"] == "9"
    assert '"carrier_id":"CORE-1"' in ct_rows[0]["s1_route"]
    assert '"accessory_id":"LINK-1"' in ct_rows[0]["shorting_link"]
    assert loop_rows[0]["resolution_status"] == "UNRESOLVED"
    assert "NO_ACTIVE_SINK" in loop_rows[0]["diagnostics"]
    assert "AMBIGUOUS_ROUTE" in loop_rows[0]["diagnostics"]
    endpoint_rows = list(csv.DictReader(io.StringIO(exports["endpoint_reconciliation_schedule.csv"])))
    assert endpoint_rows[0]["signal_id"] == "ORPHAN-SIGNAL"
    assert endpoint_rows[0]["status"] == "AMBIGUOUS"
    assert "SIGNAL_DEFINITION_MISSING" in endpoint_rows[0]["diagnostics"]


def test_export_report_counts_incomplete_routes_and_resolution_diagnostics():
    schedules = InstrumentationWiringSchedulesReadModel(
        project_id="project-3",
        activation_generation=10,
        point_to_point_list=(
            {"carrier_id": "CORE-OPEN", "complete": False},
            {"carrier_id": "CORE-OK", "complete": True},
        ),
        ct_secondary_circuit_schedule=(
            {
                "circuit_id": "CTSEC-OPEN",
                "s1_route": ({"carrier_id": "CORE-S1"},),
                "s2_route": (),
            },
        ),
        endpoint_reconciliation_schedule=(
            {
                "binding_id": "BIND-1",
                "status": "UNRESOLVED",
                "diagnostics": ("NO_PHYSICAL_ROUTE",),
            },
        ),
    )

    report = export_instrumentation_wiring_schedules(schedules)[
        "schedule_export_report.csv"
    ]
    rows = {row["schedule"]: row for row in csv.DictReader(io.StringIO(report))}

    assert rows["point_to_point_schedule.csv"]["row_count"] == "2"
    assert rows["point_to_point_schedule.csv"]["incomplete_row_count"] == "1"
    assert rows["endpoint_reconciliation_schedule.csv"]["incomplete_row_count"] == "1"
    assert "NO_PHYSICAL_ROUTE" in rows["endpoint_reconciliation_schedule.csv"]["incomplete_reasons"]
    assert rows["ct_secondary_circuit_schedule.csv"]["incomplete_row_count"] == "1"
    assert "NO_PHYSICAL_ROUTE" in rows["ct_secondary_circuit_schedule.csv"]["incomplete_reasons"]
