from __future__ import annotations

from ui.core.qt import QApplication, QEvent, QMouseEvent, QPointF, Qt
from ui.panels.voltage_transformer_secondary_circuit_panel import PTCVTSecondarySchematic


def _application() -> QApplication:
    app = QApplication.instance()
    return app if app is not None else QApplication([])


def _click(widget: PTCVTSecondarySchematic, x: int, y: int) -> None:
    event = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(x, y),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    widget.mousePressEvent(event)


def test_ptcvt_schematic_click_selects_exact_physical_hop_and_publishes_detail():
    _application()
    schematic = PTCVTSecondarySchematic()
    selected = []
    schematic.on_selection_changed = selected.append
    schematic.describe_selection = lambda: "Physical hop HOP-17 · carrier CORE-3 · PT/X1 → TB-4/1"
    schematic._register_hit(20, 30, 180, 22, "hop", "HOP-17")

    _click(schematic, 40, 40)

    assert schematic._selected == ("hop", "HOP-17")
    assert selected[-1] == "Physical hop HOP-17 · carrier CORE-3 · PT/X1 → TB-4/1"


def test_ptcvt_inventory_refresh_clears_stale_hop_selection_and_hit_regions():
    _application()
    schematic = PTCVTSecondarySchematic()
    selected = []
    schematic.on_selection_changed = selected.append
    schematic._register_hit(20, 30, 180, 22, "hop", "OLD-HOP")
    schematic._selected = ("hop", "OLD-HOP")

    schematic.set_circuit(
        {"id": "NEW-CIRCUIT", "transformer_id": "CVT-2", "phase": "B"},
        object(),
        "CVT",
    )

    assert schematic._selected is None
    assert schematic._hit_regions == []
    assert selected[-1].startswith("Select a winding terminal")
    assert schematic._record["id"] == "NEW-CIRCUIT"
    assert schematic._kind == "CVT"


def test_ptcvt_empty_inventory_projection_clears_selection_before_repaint():
    _application()
    schematic = PTCVTSecondarySchematic()
    schematic._register_hit(20, 30, 180, 22, "hop", "STALE-HOP")
    schematic._selected = ("hop", "STALE-HOP")

    schematic.set_circuit({}, None, "PT")

    assert schematic._selected is None
    assert schematic._hit_regions == []
    assert schematic._record == {}
    assert schematic._inventory is None


def test_ptcvt_diagnostic_findings_resolve_to_their_exact_accessory_records():
    from types import SimpleNamespace

    _application()
    schematic = PTCVTSecondarySchematic()
    schematic._record = {
        "id": "CVT-CIRCUIT-1",
        "fuse_accessory_id": "FUSE-1",
        "earth_accessory_id": "EARTH-1",
        "a_carrier_ids": (),
        "b_carrier_ids": (),
    }
    schematic._inventory = SimpleNamespace(
        cores=(),
        panel_wires=(),
        connection_hops=(),
        terminal_accessories=(),
    )
    schematic._diagnostic_summary = lambda: ("OPEN_FUSE", "OPEN_FUSE, MISSING_PE")

    targets = schematic._diagnostic_targets()

    assert targets == (
        ("OPEN_FUSE", "accessory", "FUSE-1"),
        ("MISSING_PE", "accessory", "EARTH-1"),
    )
