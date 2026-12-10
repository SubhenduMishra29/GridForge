import csv
import json
from io import StringIO

import pytest

from core.application.instrumentation_wiring_schedule_export import (
    export_instrumentation_wiring_schedules,
)
from core.application.read_models import InstrumentationWiringSchedulesReadModel


def _rows(document):
    return tuple(csv.DictReader(StringIO(document)))


def test_export_emits_all_schedules_with_project_and_generation_headers():
    schedules = InstrumentationWiringSchedulesReadModel(
        project_id="project-17",
        activation_generation=8,
        cable_schedule=({"cable_id": "C-1", "cable_tag": "CTRL-01"},),
    )

    exports = export_instrumentation_wiring_schedules(schedules)

    assert "cable_schedule.csv" in exports
    assert "core_schedule.csv" in exports
    assert "terminal_block_schedule.csv" in exports
    assert "ct_secondary_circuit_schedule.csv" in exports
    assert "voltage_transformer_secondary_schedule.csv" in exports
    assert "instrument_loop_schedule.csv" in exports
    assert "schedule_export_report.csv" in exports

    cable = _rows(exports["cable_schedule.csv"])
    assert len(cable) == 1
    assert cable[0]["project_id"] == "project-17"
    assert cable[0]["activation_generation"] == "8"
    assert cable[0]["cable_id"] == "C-1"

    # Empty schedules retain their complete schema and provenance header.
    empty = _rows(exports["core_schedule.csv"])
    assert empty == ()


def test_export_encodes_nested_route_and_terminal_data_as_stable_json():
    schedules = InstrumentationWiringSchedulesReadModel(
        project_id="project-18",
        activation_generation=2,
        endpoint_reconciliation_schedule=(
            {
                "binding_id": "binding-1",
                "physical_route": (
                    {"terminal": "TB-2:4", "metadata": {"z": 2, "a": 1}},
                ),
                "diagnostics": ("ROUTE_REVIEW",),
            },
        ),
    )

    exports = export_instrumentation_wiring_schedules(schedules)
    row = _rows(exports["endpoint_reconciliation_schedule.csv"])[0]

    assert json.loads(row["physical_route"]) == [
        {"terminal": "TB-2:4", "metadata": {"a": 1, "z": 2}}
    ]
    assert row["diagnostics"] == '["ROUTE_REVIEW"]'


def test_completeness_report_counts_incomplete_rows_and_reasons():
    schedules = InstrumentationWiringSchedulesReadModel(
        project_id="project-19",
        activation_generation=3,
        core_schedule=(
            {"carrier_id": "CORE-1", "missing": True, "terminal_path": ()},
            {"carrier_id": "CORE-2", "missing": False, "terminal_path": ("TB1:1", "TB2:2")},
        ),
        endpoint_reconciliation_schedule=(
            {"binding_id": "B-1", "status": "AMBIGUOUS", "diagnostics": ("MULTIPLE_ROUTES",)},
        ),
    )

    report = _rows(export_instrumentation_wiring_schedules(schedules)["schedule_export_report.csv"])
    by_name = {row["schedule"]: row for row in report}

    core = by_name["core_schedule.csv"]
    assert core["row_count"] == "2"
    assert core["incomplete_row_count"] == "1"
    assert json.loads(core["incomplete_reasons"]) == [
        "MISSING_CARRIER",
        "NO_PHYSICAL_ROUTE",
    ]

    endpoint = by_name["endpoint_reconciliation_schedule.csv"]
    assert endpoint["incomplete_row_count"] == "1"
    assert json.loads(endpoint["incomplete_reasons"]) == [
        "MULTIPLE_ROUTES",
        "STATUS=AMBIGUOUS",
    ]


def test_export_rejects_non_schedule_read_model():
    with pytest.raises(TypeError, match="InstrumentationWiringSchedulesReadModel"):
        export_instrumentation_wiring_schedules({"project_id": "not-a-read-model"})
