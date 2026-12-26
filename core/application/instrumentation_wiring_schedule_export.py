"""Deterministic CSV export for canonical instrumentation wiring schedules.

This module serializes detached Application read models only. It does not
construct or infer routes, terminals, ratings, or endpoint relationships.
"""
from __future__ import annotations

import csv
import io
import json
from collections.abc import Mapping
from typing import Any

from core.application.read_models import InstrumentationWiringSchedulesReadModel


_SCHEDULES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("cable_schedule", "cable_schedule.csv", (
        "cable_id", "cable_tag", "service", "core_count", "cable_type",
        "conductor_material", "cross_section_mm2", "rated_voltage_v", "length_m",
        "from_location", "to_location", "revision", "lifecycle_status", "cores",
        "signal_tags",
    )),
    ("core_schedule", "core_schedule.csv", (
        "carrier_kind", "carrier_id", "carrier_tag", "cable_id", "cable_tag",
        "core_number", "conductor_role", "colour", "pair_id", "terminal_path",
        "signal_ids", "signal_tags", "source_channel_ids", "directions",
        "missing",
    )),
    ("terminal_plan", "terminal_block_schedule.csv", (
        "terminal_block_id", "terminal_block_tag", "panel_id", "location",
        "terminal_count", "terminal_type", "manufacturer", "part_number",
        "revision", "lifecycle_status", "terminals", "accessories",
    )),
    ("endpoint_reconciliation_schedule", "endpoint_reconciliation_schedule.csv", (
        "binding_id", "signal_id", "endpoint_kind", "endpoint_id", "owner_id",
        "port", "channel_id", "direction", "status", "diagnostics", "carrier_ids",
        "physical_sink_terminal", "physical_route",
    )),
    ("ct_secondary_circuit_schedule", "ct_secondary_circuit_schedule.csv", (
        "circuit_id", "ct_id", "phase", "secondary_state", "s1_terminal",
        "s2_terminal", "s1_route", "s2_route", "shorting_link",
        "shorting_s1_terminal", "shorting_s2_terminal", "test_disconnect",
        "test_disconnect_ct_s1", "test_disconnect_ct_s2",
        "test_disconnect_burden_s1", "test_disconnect_burden_s2",
    )),
    ("voltage_transformer_secondary_schedule", "voltage_transformer_secondary_schedule.csv", (
        "circuit_id", "transformer_kind", "transformer_id", "phase", "state",
        "secondary_a_terminal", "secondary_b_terminal", "a_route", "b_route",
        "a_destination", "b_destination", "fused_leg", "fuse", "fuse_input",
        "fuse_output", "earth", "earth_secondary", "earth_pe",
    )),
    ("interconnection_list", "interconnection_schedule.csv", (
        "carrier_kind", "carrier_id", "carrier_tag", "cable_id", "cable_tag",
        "core_number", "signal_tags", "source_channel_ids", "directions",
        "from_terminal", "to_terminal", "hop_number", "accessory_kind",
        "accessory_state", "conductive",
    )),
    ("point_to_point_list", "point_to_point_schedule.csv", (
        "carrier_kind", "carrier_id", "carrier_tag", "cable_id", "cable_tag",
        "core_number", "conductor_role", "signal_tags", "source_channel_ids",
        "directions", "from_terminal", "to_terminal", "intermediate_terminals",
        "terminal_path", "complete", "accessory_kind", "accessory_state",
        "conductive",
    )),
    ("instrument_loop_schedule", "instrument_loop_schedule.csv", (
        "signal_id", "signal_tag", "description", "signal_kind", "unit", "phase",
        "sources", "consumers", "carriers", "resolution_status", "diagnostics",
    )),
)


def _csv_value(value: Any) -> Any:
    """Encode structured values as stable JSON while preserving scalar values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Mapping):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    return str(value)


def _json_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _cell(value: Any) -> Any:
    normalized = _csv_value(value)
    if isinstance(normalized, (dict, list)):
        return json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return normalized




def _incomplete_reasons(record: Mapping[str, Any]) -> tuple[str, ...]:
    reasons: set[str] = set()
    if record.get("missing") is True:
        reasons.add("MISSING_CARRIER")
    if record.get("complete") is False:
        reasons.add("INCOMPLETE_ROUTE")
    for key in ("s1_route", "s2_route", "a_route", "b_route", "physical_route", "terminal_path"):
        if key in record and not record.get(key):
            reasons.add("NO_PHYSICAL_ROUTE")
    for key in ("status", "resolution_status"):
        value = record.get(key)
        if value is not None and str(value).upper() not in {"RESOLVED", "COMPLETE", "OK", "CLOSED"}:
            reasons.add(f"{key.upper()}={value}")
    diagnostics = record.get("diagnostics", ())
    if isinstance(diagnostics, (tuple, list, set, frozenset)):
        reasons.update(str(item) for item in diagnostics if item)
    elif diagnostics:
        reasons.add(str(diagnostics))
    return tuple(sorted(reasons))


def _export_report(schedules: InstrumentationWiringSchedulesReadModel) -> str:
    stream = io.StringIO(newline="")
    fields = ("schedule", "row_count", "incomplete_row_count", "incomplete_reasons")
    writer = csv.DictWriter(stream, fieldnames=("project_id", "activation_generation", *fields), lineterminator="\n")
    writer.writeheader()
    for attribute, filename, _ in _SCHEDULES:
        records = tuple(getattr(schedules, attribute))
        incomplete = [_incomplete_reasons(item) for item in records]
        reasons = sorted({reason for row in incomplete for reason in row})
        writer.writerow({
            "project_id": schedules.project_id,
            "activation_generation": schedules.activation_generation,
            "schedule": filename,
            "row_count": len(records),
            "incomplete_row_count": sum(bool(row) for row in incomplete),
            "incomplete_reasons": json.dumps(reasons, ensure_ascii=False, separators=(",", ":")),
        })
    return stream.getvalue()

def export_instrumentation_wiring_schedules(
    schedules: InstrumentationWiringSchedulesReadModel,
) -> dict[str, str]:
    """Return one UTF-8 CSV document per schedule, keyed by stable filename.

    All files carry project identity and activation generation. Empty schedules
    still contain their complete header, and nested route/terminal/diagnostic
    values are retained as deterministic JSON cells.
    """
    if not isinstance(schedules, InstrumentationWiringSchedulesReadModel):
        raise TypeError("schedules must be an InstrumentationWiringSchedulesReadModel.")

    exports: dict[str, str] = {}
    for attribute, filename, fields in _SCHEDULES:
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(
            stream,
            fieldnames=("project_id", "activation_generation", *fields),
            extrasaction="ignore",
            lineterminator="\n",
        )
        writer.writeheader()
        for record in getattr(schedules, attribute):
            row = {
                "project_id": schedules.project_id,
                "activation_generation": schedules.activation_generation,
            }
            row.update({field: _cell(record.get(field)) for field in fields})
            writer.writerow(row)
        exports[filename] = stream.getvalue()
    exports["schedule_export_report.csv"] = _export_report(schedules)
    return exports


__all__ = ["export_instrumentation_wiring_schedules"]
