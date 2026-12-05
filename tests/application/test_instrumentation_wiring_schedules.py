from core.application.instrumentation_wiring_schedules import build_instrumentation_wiring_schedules
from core.application.read_models import (
    InstrumentationWiringReadModel,
    SignalEndpointResolutionReadModel,
)


def _empty_wiring(**overrides):
    values = {
        "project_id": "project-1",
        "activation_generation": 1,
        "cables": (),
        "cores": (),
        "panel_wires": (),
        "signals": (),
        "signal_bindings": (),
        "tag_policy": (),
    }
    values.update(overrides)
    return InstrumentationWiringReadModel(**values)


def test_schedule_read_model_exposes_empty_ct_schedule():
    schedules = build_instrumentation_wiring_schedules(_empty_wiring())

    assert schedules.ct_secondary_circuit_schedule == ()
    assert schedules.cable_schedule == ()
    assert schedules.terminal_plan == ()


def test_ct_secondary_schedule_preserves_routes_and_shorting_accessory_identity():
    s1_source = {
        "equipment_id": "CT-1",
        "terminal_role": "S1",
        "designation": "S1",
        "terminal_point_id": None,
    }
    s2_source = {
        "equipment_id": "CT-1",
        "terminal_role": "S2",
        "designation": "S2",
        "terminal_point_id": None,
    }
    s1_end = {
        "equipment_id": "TB-1",
        "terminal_role": "1",
        "designation": "X1:1",
        "terminal_point_id": "TP-S1",
    }
    s2_end = {
        "equipment_id": "TB-1",
        "terminal_role": "2",
        "designation": "X1:2",
        "terminal_point_id": "TP-S2",
    }
    wiring = _empty_wiring(
        cores=(
            {
                "id": "CORE-S1",
                "cable_id": "CABLE-1",
                "core_tag": "C1",
                "core_number": 1,
                "role": "SIGNAL",
                "colour": "RED",
                "pair_id": None,
                "terminal_path": (s1_source, s1_end),
            },
            {
                "id": "CORE-S2",
                "cable_id": "CABLE-1",
                "core_tag": "C2",
                "core_number": 2,
                "role": "RETURN",
                "colour": "BLACK",
                "pair_id": None,
                "terminal_path": (s2_source, s2_end),
            },
        ),
        terminal_blocks=(
            {
                "id": "TB-1",
                "tag": "X1",
                "panel_id": "PANEL-1",
                "location": "Protection panel",
                "terminal_count": 2,
                "terminal_type": "feed-through",
                "lifecycle_status": "INSTALLED",
            },
        ),
        terminal_points=(
            {
                "id": "TP-S1",
                "terminal_block_id": "TB-1",
                "terminal_number": "1",
                "designation": "X1:1",
                "lifecycle_status": "INSTALLED",
            },
            {
                "id": "TP-S2",
                "terminal_block_id": "TB-1",
                "terminal_number": "2",
                "designation": "X1:2",
                "lifecycle_status": "INSTALLED",
            },
        ),
        terminal_accessories=(
            {
                "id": "LINK-1",
                "tag": "SL-1",
                "kind": "SHORTING_LINK",
                "state": "CLOSED",
                "terminal_block_id": "TB-1",
                "terminal_point_ids": ("TP-S1", "TP-S2"),
                "conductive_pairs": (("TP-S1", "TP-S2"),),
            },
        ),
        ct_secondary_circuits=(
            {
                "id": "CTSEC-1",
                "ct_id": "CT-1",
                "phase": "A",
                "secondary_state": "OPEN",
                "s1_terminal": s1_source,
                "s2_terminal": s2_source,
                "s1_carrier_ids": ("CORE-S1",),
                "s2_carrier_ids": ("CORE-S2",),
                "shorting_accessory_id": "LINK-1",
                "shorting_s1_terminal_point_id": "TP-S1",
                "shorting_s2_terminal_point_id": "TP-S2",
                "test_disconnect_accessory_id": None,
                "test_disconnect_ct_s1_terminal_point_id": None,
                "test_disconnect_ct_s2_terminal_point_id": None,
                "test_disconnect_burden_s1_terminal_point_id": None,
                "test_disconnect_burden_s2_terminal_point_id": None,
            },
        ),
    )

    schedules = build_instrumentation_wiring_schedules(wiring)
    assert len(schedules.ct_secondary_circuit_schedule) == 1
    circuit = schedules.ct_secondary_circuit_schedule[0]
    assert circuit["circuit_id"] == "CTSEC-1"
    assert circuit["ct_id"] == "CT-1"
    assert circuit["phase"] == "A"
    assert circuit["secondary_state"] == "OPEN"
    assert [item["carrier_id"] for item in circuit["s1_route"]] == ["CORE-S1"]
    assert [item["carrier_id"] for item in circuit["s2_route"]] == ["CORE-S2"]
    assert circuit["shorting_link"]["accessory_id"] == "LINK-1"
    assert circuit["shorting_link"]["conductive"] is True
    assert circuit["shorting_s1_terminal"]["terminal_point_id"] == "TP-S1"
    assert circuit["shorting_s2_terminal"]["terminal_point_id"] == "TP-S2"
    assert circuit["test_disconnect"] is None


def test_endpoint_reconciliation_schedule_retains_orphan_and_ambiguous_resolution():
    wiring = _empty_wiring()
    resolution = SignalEndpointResolutionReadModel(
        project_id="project-1",
        activation_generation=1,
        binding_id="ENDPOINT-1",
        signal_id="MISSING-SIGNAL",
        endpoint_kind="PROTECTION_INPUT",
        endpoint_id="RELAY-IN-1",
        owner_id="RELAY-1",
        port="I_A",
        channel_id=None,
        status="AMBIGUOUS",
        diagnostics=("SIGNAL_DEFINITION_MISSING", "MULTIPLE_PHYSICAL_ROUTES"),
        carrier_ids=("CORE-1", "CORE-2"),
    )

    schedules = build_instrumentation_wiring_schedules(wiring, (resolution,))

    assert len(schedules.endpoint_reconciliation_schedule) == 1
    endpoint = schedules.endpoint_reconciliation_schedule[0]
    assert endpoint["binding_id"] == "ENDPOINT-1"
    assert endpoint["signal_id"] == "MISSING-SIGNAL"
    assert endpoint["status"] == "AMBIGUOUS"
    assert endpoint["diagnostics"] == (
        "SIGNAL_DEFINITION_MISSING", "MULTIPLE_PHYSICAL_ROUTES"
    )
    assert endpoint["carrier_ids"] == ("CORE-1", "CORE-2")
