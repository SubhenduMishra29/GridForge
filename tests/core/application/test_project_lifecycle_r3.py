"""R3 project lifecycle integration tests."""

import pytest

from core.application.bootstrap import create_application
from core.application.project_presentation import ProjectPresentationCollection
from core.application.commands.sld_commands import SetSLDNodePositionCommand
from core.application.services.sld_service import SLDService
from core.model.bus import Bus
from core.model.ct import CurrentTransformer
from core.model.pt import PT
from core.model.instrument_wiring import (
    CableAssembly, CableCore, CarrierKind, CTSecondaryCircuit,
    CTSecondaryCircuitState, InstrumentationWiringInventory, SignalCarrierBinding,
    VoltageTransformerKind, VoltageTransformerSecondaryCircuit,
    VoltageTransformerSecondaryState,
    SignalDefinition, SignalKind, TerminalAccessory, TerminalAccessoryKind,
    TerminalAccessoryState, TerminalBlock, TerminalPoint, WiringConductorRole,
    WiringTerminalReference,
)
from core.network import Network
from ui.sld.sld_document import SLDDocument


def _network() -> Network:
    network = Network()
    network.add_bus(Bus("BUS-001", name="Bus 1", nominal_voltage_kv=132.0))
    network.add_bus(Bus("BUS-002", name="Bus 2", nominal_voltage_kv=33.0))
    return network


def _presentation(project_id: str = "PROJECT-001") -> SLDDocument:
    document = SLDDocument(document_id="SLD-001", name="Main SLD", project_id=project_id)
    document.model.create_node("SLD-NODE-001", "BUS-001", 100.0, 200.0)
    document.model.create_node("SLD-NODE-002", "BUS-002", 400.0, 300.0)
    return document


def _serializer(document: SLDDocument) -> dict:
    # Modified/dirty is transient lifecycle state, not canonical SLD data.
    return document.to_dict()


def _deserializer(data: dict) -> SLDDocument:
    return SLDDocument.from_dict(data)


def _serialize_collection(collection: ProjectPresentationCollection) -> dict:
    return {
        "schema": 1,
        "documents": [document.to_dict() for document in collection.documents],
        "active_document_id": collection.active_document_id,
    }


def _deserialize_collection(data: dict) -> ProjectPresentationCollection:
    documents = tuple(SLDDocument.from_dict(item) for item in data["documents"])
    return ProjectPresentationCollection.ordered(
        documents,
        data["active_document_id"],
    )


def _configure_collection_persistence(application, presentation: SLDDocument) -> None:
    lifecycle = application.project_lifecycle
    lifecycle.configure_presentation_collection_contract(
        serializer=_serialize_collection,
        deserializer=_deserialize_collection,
        activator=lambda _context, _collection: None,
    )
    lifecycle.configure_presentation_collection_snapshot_provider(
        lambda: ProjectPresentationCollection.single(presentation)
    )


def test_save_open_restores_sld_and_reopens_clean(tmp_path):
    application = create_application(_network())
    presentation = _presentation(application.project_lifecycle.context.project_id)
    application.attach_sld_service(SLDService(presentation))
    application.configure_project_presentation(
        presentation=presentation,
        serializer=_serializer,
        deserializer=_deserializer,
    )
    _configure_collection_persistence(application, presentation)

    path = tmp_path / "lifecycle.gridforge"
    application.save_project_as(str(path))
    assert application.is_dirty is False

    result = application.execute(SetSLDNodePositionCommand(node_id="SLD-NODE-001", x=777.0, y=888.0))
    assert result.success is True
    assert application.is_dirty is True

    application.save_project()
    assert application.is_dirty is False
    application.close_project()
    assert application.project_lifecycle.has_project is False

    application.open_project(str(path))
    restored = application.presentation
    assert isinstance(restored, SLDDocument)
    assert restored.model.get_node("SLD-NODE-001").equipment_id == "BUS-001"
    assert restored.model.get_node("SLD-NODE-001").position == (777.0, 888.0)
    assert application.is_dirty is False


def test_failed_presentation_serialization_does_not_mark_project_clean(tmp_path):
    application = create_application(_network())
    presentation = _presentation(application.project_lifecycle.context.project_id)
    application.attach_sld_service(SLDService(presentation))
    application.configure_project_presentation(
        presentation=presentation,
        serializer=_serializer,
        deserializer=_deserializer,
    )
    _configure_collection_persistence(application, presentation)
    path = tmp_path / "lifecycle.gridforge"
    application.save_project_as(str(path))

    result = application.execute(SetSLDNodePositionCommand(node_id="SLD-NODE-001", x=901.0, y=902.0))
    assert result.success is True
    assert application.is_dirty is True

    def failing_serializer(_document: SLDDocument) -> dict:
        raise RuntimeError("serialization failure")

    application.project_lifecycle.configure_presentation_collection_contract(
        serializer=lambda _collection: failing_serializer(_document=presentation),
        deserializer=_deserialize_collection,
        activator=lambda _context, _collection: None,
    )
    with pytest.raises(RuntimeError, match="serialization failure"):
        application.save_project()
    assert application.is_dirty is True


def test_application_save_close_reopen_preserves_active_instrumentation_inventory(tmp_path):
    network = Network()
    bus_1 = Bus("BUS-001", name="Bus 1", nominal_voltage_kv=132.0)
    bus_2 = Bus("BUS-002", name="Bus 2", nominal_voltage_kv=33.0)
    network.add_bus(bus_1)
    network.add_bus(bus_2)
    ct = CurrentTransformer(
        "APP-CT-001", name="CT-APP-001", p1_endpoint=bus_1, p2_endpoint=bus_2,
    )
    network.add_current_transformer(ct)
    pt = PT("APP-PT-001", name="PT-APP-001", primary_a=bus_1, primary_b=bus_2)
    network.add_potential_transformer(pt)
    application = create_application(network)
    presentation = _presentation(application.project_lifecycle.context.project_id)
    application.attach_sld_service(SLDService(presentation))
    application.configure_project_presentation(
        presentation=presentation,
        serializer=_serializer,
        deserializer=_deserializer,
    )
    _configure_collection_persistence(application, presentation)

    cable = CableAssembly(
        id="APP-CABLE-ID-1", tag="APP-C-001", service="Relay current",
        core_count=1, revision=2,
    )
    core = CableCore(
        id="APP-CORE-ID-1", cable_id=cable.id, core_number=1,
        role=WiringConductorRole.SIGNAL, core_tag="APP-C-001/1", revision=3,
    )
    signal = SignalDefinition(
        id="APP-SIGNAL-ID-1", tag="APP-IA", description="Phase A current",
        kind=SignalKind.CURRENT, unit="A", phase="A",
    )
    binding = SignalCarrierBinding(
        id="APP-BINDING-ID-1", signal_id=signal.id,
        carrier_kind=CarrierKind.CABLE_CORE, carrier_id=core.id,
        direction="SOURCE_TO_SINK",
    )
    ct_cable = CableAssembly(
        id="APP-CT-CABLE-ID", tag="APP-CT-C-001", service="CT secondary",
        core_count=2, revision=1,
    )
    ct_block = TerminalBlock(
        id="APP-CT-TB-ID", tag="APP-CT-TB-001", panel_id="PANEL-APP-01",
        location="Protection panel", terminal_count=2,
    )
    ct_s1_point = TerminalPoint(
        id="APP-CT-TP-S1", terminal_block_id=ct_block.id,
        terminal_number="1", designation="S1",
    )
    ct_s2_point = TerminalPoint(
        id="APP-CT-TP-S2", terminal_block_id=ct_block.id,
        terminal_number="2", designation="S2",
    )
    ct_shorting_link = TerminalAccessory(
        id="APP-CT-SHORT-ID", tag="APP-CT-SHORT", terminal_block_id=ct_block.id,
        kind=TerminalAccessoryKind.SHORTING_LINK,
        state=TerminalAccessoryState.CLOSED,
        terminal_point_ids=(ct_s1_point.id, ct_s2_point.id),
        conductive_pairs=((ct_s1_point.id, ct_s2_point.id),),
    )
    ct_s1 = WiringTerminalReference(ct.id, "S1", "S1")
    ct_s2 = WiringTerminalReference(ct.id, "S2", "S2")
    ct_core_s1 = CableCore(
        id="APP-CT-CORE-S1", cable_id=ct_cable.id, core_number=1,
        role=WiringConductorRole.SIGNAL,
        terminal_path=(ct_s1, WiringTerminalReference(ct_block.id, "1", "S1", ct_s1_point.id)),
    )
    ct_core_s2 = CableCore(
        id="APP-CT-CORE-S2", cable_id=ct_cable.id, core_number=2,
        role=WiringConductorRole.RETURN,
        terminal_path=(ct_s2, WiringTerminalReference(ct_block.id, "2", "S2", ct_s2_point.id)),
    )
    ct_circuit = CTSecondaryCircuit(
        id="APP-CT-CIRCUIT-ID", ct_id=ct.id, phase="A",
        s1_terminal=ct_s1, s2_terminal=ct_s2,
        s1_carrier_ids=(ct_core_s1.id,), s2_carrier_ids=(ct_core_s2.id,),
        shorting_accessory_id=ct_shorting_link.id,
        shorting_s1_terminal_point_id=ct_s1_point.id,
        shorting_s2_terminal_point_id=ct_s2_point.id,
        secondary_state=CTSecondaryCircuitState.OPEN,
    )

    pt_cable = CableAssembly(
        id="APP-PT-CABLE-ID", tag="APP-PT-C-001", service="PT secondary",
        core_count=3, revision=1,
    )
    pt_block = TerminalBlock(
        id="APP-PT-TB-ID", tag="APP-PT-TB-001", panel_id="PANEL-APP-01",
        location="Metering panel", terminal_count=5,
    )
    pt_fuse_in = TerminalPoint(
        id="APP-PT-TP-FUSE-IN", terminal_block_id=pt_block.id,
        terminal_number="1", designation="X1:1", function="FUSE_INPUT",
    )
    pt_fuse_out = TerminalPoint(
        id="APP-PT-TP-FUSE-OUT", terminal_block_id=pt_block.id,
        terminal_number="2", designation="X1:2", function="FUSE_OUTPUT",
    )
    pt_a_dest = TerminalPoint(
        id="APP-PT-TP-A", terminal_block_id=pt_block.id,
        terminal_number="3", designation="X1:3",
    )
    pt_b_dest = TerminalPoint(
        id="APP-PT-TP-B", terminal_block_id=pt_block.id,
        terminal_number="4", designation="X1:4",
    )
    pt_pe = TerminalPoint(
        id="APP-PT-TP-PE", terminal_block_id=pt_block.id,
        terminal_number="5", designation="PE", function="PE",
    )
    pt_fuse = TerminalAccessory(
        id="APP-PT-FUSE-ID", tag="APP-PT-FUSE", terminal_block_id=pt_block.id,
        kind=TerminalAccessoryKind.FUSE_LINK,
        state=TerminalAccessoryState.CLOSED,
        terminal_point_ids=(pt_fuse_in.id, pt_fuse_out.id),
        conductive_pairs=((pt_fuse_in.id, pt_fuse_out.id),),
    )
    pt_earth = TerminalAccessory(
        id="APP-PT-EARTH-ID", tag="APP-PT-EARTH", terminal_block_id=pt_block.id,
        kind=TerminalAccessoryKind.EARTH_LINK,
        state=TerminalAccessoryState.CLOSED,
        terminal_point_ids=(pt_a_dest.id, pt_pe.id),
        conductive_pairs=((pt_a_dest.id, pt_pe.id),),
    )
    pt_a = WiringTerminalReference(pt.id, "secondary_a", "secondary_a")
    pt_b = WiringTerminalReference(pt.id, "secondary_b", "secondary_b")
    pt_fuse_in_ref = WiringTerminalReference(pt_block.id, "1", "X1:1", pt_fuse_in.id)
    pt_fuse_out_ref = WiringTerminalReference(pt_block.id, "2", "X1:2", pt_fuse_out.id)
    pt_a_dest_ref = WiringTerminalReference(pt_block.id, "3", "X1:3", pt_a_dest.id)
    pt_b_dest_ref = WiringTerminalReference(pt_block.id, "4", "X1:4", pt_b_dest.id)
    pt_core_a_pre = CableCore(
        id="APP-PT-CORE-A-PRE", cable_id=pt_cable.id, core_number=1,
        role=WiringConductorRole.SIGNAL,
        terminal_path=(pt_a, pt_fuse_in_ref),
    )
    pt_core_a_post = CableCore(
        id="APP-PT-CORE-A-POST", cable_id=pt_cable.id, core_number=2,
        role=WiringConductorRole.SIGNAL,
        terminal_path=(pt_fuse_out_ref, pt_a_dest_ref),
    )
    pt_core_b = CableCore(
        id="APP-PT-CORE-B", cable_id=pt_cable.id, core_number=3,
        role=WiringConductorRole.RETURN,
        terminal_path=(pt_b, pt_b_dest_ref),
    )
    pt_circuit = VoltageTransformerSecondaryCircuit(
        id="APP-PT-CIRCUIT-ID", transformer_kind=VoltageTransformerKind.PT,
        transformer_id=pt.id, phase="A",
        secondary_a_terminal=pt_a, secondary_b_terminal=pt_b,
        a_carrier_ids=(pt_core_a_pre.id, pt_core_a_post.id),
        b_carrier_ids=(pt_core_b.id,),
        a_destination_terminal_point_id=pt_a_dest.id,
        b_destination_terminal_point_id=pt_b_dest.id,
        fused_leg="A", fuse_accessory_id=pt_fuse.id,
        fuse_input_terminal_point_id=pt_fuse_in.id,
        fuse_output_terminal_point_id=pt_fuse_out.id,
        earth_accessory_id=pt_earth.id,
        earth_secondary_terminal_point_id=pt_a_dest.id,
        earth_pe_terminal_point_id=pt_pe.id,
        state=VoltageTransformerSecondaryState.IN_SERVICE,
    )
    inventory = InstrumentationWiringInventory(
        cables=(cable, ct_cable, pt_cable),
        cores=(core, ct_core_s1, ct_core_s2, pt_core_a_pre, pt_core_a_post, pt_core_b),
        terminal_blocks=(ct_block, pt_block),
        terminal_points=(ct_s1_point, ct_s2_point, pt_fuse_in, pt_fuse_out, pt_a_dest, pt_b_dest, pt_pe),
        terminal_accessories=(ct_shorting_link, pt_fuse, pt_earth),
        ct_secondary_circuits=(ct_circuit,),
        voltage_transformer_secondary_circuits=(pt_circuit,),
        signals=(signal,), signal_bindings=(binding,),
    )
    wiring_service = application.instrumentation_wiring_service
    assert wiring_service.project_id == application.project_lifecycle.context.project_id
    assert wiring_service.activation_generation == application.project_lifecycle.activation_generation
    assert wiring_service.snapshot_state().network is application.project_lifecycle.network
    command = wiring_service.create_replace_command(inventory)
    result = application.execute(command)
    assert result.success is True
    assert wiring_service.inventory == inventory

    path = tmp_path / "application-wiring.gridforge"
    application.save_project_as(str(path))
    application.close_project()
    assert wiring_service.inventory == InstrumentationWiringInventory()

    application.open_project(str(path))
    assert application.instrumentation_wiring_service.inventory == inventory
    restored_ct = application.instrumentation_wiring_service.inventory.ct_secondary_circuits[0]
    assert restored_ct.id == "APP-CT-CIRCUIT-ID"
    assert restored_ct.s1_carrier_ids == ("APP-CT-CORE-S1",)
    assert restored_ct.s2_carrier_ids == ("APP-CT-CORE-S2",)
    assert restored_ct.shorting_accessory_id == "APP-CT-SHORT-ID"
    restored_pt = application.instrumentation_wiring_service.inventory.voltage_transformer_secondary_circuits[0]
    assert restored_pt.id == "APP-PT-CIRCUIT-ID"
    assert restored_pt.transformer_kind is VoltageTransformerKind.PT
    assert restored_pt.a_carrier_ids == ("APP-PT-CORE-A-PRE", "APP-PT-CORE-A-POST")
    assert restored_pt.b_carrier_ids == ("APP-PT-CORE-B",)
    assert restored_pt.fuse_accessory_id == "APP-PT-FUSE-ID"
    assert restored_pt.earth_accessory_id == "APP-PT-EARTH-ID"
    assert restored_pt.earth_pe_terminal_point_id == "APP-PT-TP-PE"
    assert application.instrumentation_wiring_service.project_id == application.project_lifecycle.context.project_id
    assert application.instrumentation_wiring_service.activation_generation == application.project_lifecycle.activation_generation
    assert application.is_dirty is False
