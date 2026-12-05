from core.application.services.instrumentation_wiring_schedules import (
    build_cable_core_schedule,
    build_panel_wire_schedule,
    build_signal_loop_schedule,
    build_terminal_accessory_schedule,
)
from core.model.instrument_wiring import (
    CableAssembly,
    CableCore,
    CarrierKind,
    InstrumentationWiringInventory,
    PanelWire,
    PhysicalConnectionHop,
    SignalCarrierBinding,
    SignalDefinition,
    SignalKind,
    TerminalAccessory,
    TerminalAccessoryKind,
    TerminalAccessoryState,
    TerminalBlock,
    TerminalPoint,
    WiringConductorRole,
    WiringTerminalReference,
)


def _inventory():
    source = WiringTerminalReference("TX-1", "AI", "1+")
    junction = WiringTerminalReference("JB-1", "TB", "1")
    destination = WiringTerminalReference("PLC-1", "AI", "CH1+")
    cable = CableAssembly(id="cable-1", tag="CAB-001", service="4-20 mA", core_count=1)
    core = CableCore(
        id="core-1", cable_id=cable.id, core_number=1,
        role=WiringConductorRole.SIGNAL, terminal_path=(source, junction, destination),
        core_tag="CAB-001-1",
    )
    wire = PanelWire(
        id="wire-1", tag="W-001", role=WiringConductorRole.SIGNAL,
        terminal_path=(junction, destination),
    )
    signal = SignalDefinition(
        id="signal-1", tag="FIT-001.PV", description="Flow transmitter process value",
        kind=SignalKind.ANALOG, unit="mA",
    )
    hop1 = PhysicalConnectionHop(
        id="hop-1", from_terminal=source, to_terminal=junction,
        carrier_kind=CarrierKind.CABLE_CORE, carrier_id=core.id,
    )
    hop2 = PhysicalConnectionHop(
        id="hop-2", from_terminal=junction, to_terminal=destination,
        carrier_kind=CarrierKind.CABLE_CORE, carrier_id=core.id,
    )
    binding = SignalCarrierBinding(
        id="binding-1", signal_id=signal.id,
        carrier_kind=CarrierKind.CABLE_CORE, carrier_id=core.id,
        direction="SOURCE_TO_SINK",
    )
    return InstrumentationWiringInventory(
        cables=(cable,), cores=(core,), panel_wires=(wire,),
        signals=(signal,), signal_bindings=(binding,), connection_hops=(hop1, hop2),
    )


def test_cable_and_panel_wire_schedules_use_stable_hop_ids():
    inventory = _inventory()
    cable_rows = build_cable_core_schedule(inventory)
    wire_rows = build_panel_wire_schedule(inventory)
    assert [row.hop_id for row in cable_rows] == ["hop-1", "hop-2"]
    assert cable_rows[0].from_terminal.designation == "1+"
    assert [row.hop_id for row in wire_rows] == [None]
    assert wire_rows[0].lifecycle_status == "UNMAPPED_LEGACY"


def test_signal_loop_schedule_joins_signal_binding_and_physical_hops():
    rows = build_signal_loop_schedule(_inventory())
    assert len(rows) == 1
    row = rows[0]
    assert row.signal_tag == "FIT-001.PV"
    assert row.binding_id == "binding-1"
    assert row.carrier_id == "core-1"
    assert row.hop_ids == ("hop-1", "hop-2")
    assert row.physical_route_status == "MAPPED"


def test_legacy_route_is_visible_without_fabricating_hop_identity():
    inventory = _inventory()
    legacy = InstrumentationWiringInventory(
        cables=inventory.cables, cores=inventory.cores, panel_wires=inventory.panel_wires,
        signals=inventory.signals, signal_bindings=inventory.signal_bindings,
    )
    rows = build_cable_core_schedule(legacy)
    assert [row.hop_id for row in rows] == [None, None]
    assert all(row.lifecycle_status == "UNMAPPED_LEGACY" for row in rows)
    loop = build_signal_loop_schedule(legacy)[0]
    assert loop.hop_ids == ()
    assert loop.physical_route_status == "UNMAPPED_LEGACY"



def test_signal_loop_schedule_does_not_report_retired_hops_as_active_route():
    inventory = _inventory()
    retired_hops = tuple(
        PhysicalConnectionHop(
            id=hop.id,
            from_terminal=hop.from_terminal,
            to_terminal=hop.to_terminal,
            carrier_kind=hop.carrier_kind,
            carrier_id=hop.carrier_id,
            revision=hop.revision + 1,
            lifecycle_status="RETIRED",
        )
        for hop in inventory.connection_hops
    )
    retired_inventory = InstrumentationWiringInventory(
        cables=inventory.cables,
        cores=inventory.cores,
        panel_wires=inventory.panel_wires,
        signals=inventory.signals,
        signal_bindings=inventory.signal_bindings,
        connection_hops=retired_hops,
    )

    row = build_signal_loop_schedule(retired_inventory)[0]
    assert row.hop_ids == ()
    assert row.physical_route_status == "RETIRED"


def test_signal_loop_schedule_reports_only_current_hops_after_route_revision():
    inventory = _inventory()
    retired = PhysicalConnectionHop(
        id="hop-old",
        from_terminal=inventory.connection_hops[0].from_terminal,
        to_terminal=inventory.connection_hops[0].to_terminal,
        carrier_kind=CarrierKind.CABLE_CORE,
        carrier_id="core-1",
        revision=2,
        lifecycle_status="REPLACED",
    )
    current = PhysicalConnectionHop(
        id="hop-current",
        from_terminal=inventory.connection_hops[0].from_terminal,
        to_terminal=inventory.connection_hops[0].to_terminal,
        carrier_kind=CarrierKind.CABLE_CORE,
        carrier_id="core-1",
        revision=1,
        lifecycle_status="INSTALLED",
        supersedes_hop_id="hop-old",
    )
    revised = InstrumentationWiringInventory(
        cables=inventory.cables,
        cores=inventory.cores,
        panel_wires=inventory.panel_wires,
        signals=inventory.signals,
        signal_bindings=inventory.signal_bindings,
        connection_hops=(retired, current),
    )

    row = build_signal_loop_schedule(revised)[0]
    assert row.hop_ids == ("hop-current",)
    assert row.physical_route_status == "MAPPED"


def test_terminal_accessory_schedule_preserves_declared_state_and_terminal_lifecycle():
    block = TerminalBlock(
        id="tb-schedule", tag="TB-SCHEDULE", panel_id="PANEL-1",
        location="MCC-1", terminal_count=2, lifecycle_status="INSTALLED",
    )
    points = (
        TerminalPoint(
            id="tp-schedule-1", terminal_block_id=block.id,
            terminal_number="1", designation="X1:1", lifecycle_status="INSTALLED",
        ),
        TerminalPoint(
            id="tp-schedule-2", terminal_block_id=block.id,
            terminal_number="2", designation="X1:2", lifecycle_status="INSTALLED",
        ),
    )
    accessories = tuple(
        TerminalAccessory(
            id=f"acc-{state.value.lower()}", tag=f"ACC-{state.value}",
            terminal_block_id=block.id, kind=TerminalAccessoryKind.FUSE_LINK,
            state=state, terminal_point_ids=tuple(point.id for point in points),
            conductive_pairs=((points[0].id, points[1].id),),
        )
        for state in (
            TerminalAccessoryState.CLOSED,
            TerminalAccessoryState.OPEN,
            TerminalAccessoryState.UNKNOWN,
            TerminalAccessoryState.REMOVED,
        )
    )
    inventory = InstrumentationWiringInventory(
        terminal_blocks=(block,), terminal_points=points,
        terminal_accessories=accessories,
    )

    rows = build_terminal_accessory_schedule(inventory)

    assert [row.continuity_status for row in rows] == [
        "DECLARED_CLOSED", "OPEN_INTERRUPTED", "REMOVED", "UNKNOWN_UNVERIFIED",
    ]
    assert all(row.terminal_point_lifecycle == (
        ("tp-schedule-1", "INSTALLED"), ("tp-schedule-2", "INSTALLED"),
    ) for row in rows)


def test_terminal_accessory_schedule_does_not_classify_earth_link_as_series_signal():
    block = TerminalBlock(
        id="tb-earth-schedule", tag="TB-EARTH-SCHEDULE", panel_id="PANEL-1",
        location="MCC-1", terminal_count=2,
    )
    points = (
        TerminalPoint(id="tp-earth-1", terminal_block_id=block.id, terminal_number="1", designation="1"),
        TerminalPoint(id="tp-earth-2", terminal_block_id=block.id, terminal_number="2", designation="2"),
    )
    earth = TerminalAccessory(
        id="earth-schedule", tag="EARTH-SCHEDULE", terminal_block_id=block.id,
        kind=TerminalAccessoryKind.EARTH_LINK, state=TerminalAccessoryState.CLOSED,
        terminal_point_ids=("tp-earth-1", "tp-earth-2"),
        conductive_pairs=(("tp-earth-1", "tp-earth-2"),),
    )
    inventory = InstrumentationWiringInventory(
        terminal_blocks=(block,), terminal_points=points, terminal_accessories=(earth,),
    )

    row = build_terminal_accessory_schedule(inventory)[0]

    assert row.continuity_status == "NON_SIGNAL_ACCESSORY"
    assert row.declared_state == "CLOSED"
