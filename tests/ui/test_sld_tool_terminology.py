from ui.tools.tool_definition import contextual_tool_definitions


def test_sld_tool_metadata_distinguishes_simple_wire_from_line_and_cable_assets() -> None:
    definitions = {
        item.tool_id: item
        for item in contextual_tool_definitions((
            "wire", "line", "cable"
        ), editor_type="sld")
    }

    assert definitions["wire"].display_name == "Simple Wire (direct connection)"
    assert "no conductor impedance" in definitions["wire"].description
    assert definitions["line"].display_name == "Transmission Line (asset)"
    assert "branch asset" in definitions["line"].description
    assert definitions["cable"].display_name == "Power Cable (asset)"
    assert "branch asset" in definitions["cable"].description

    
def test_equipment_palette_uses_asset_labels_for_line_and_cable() -> None:
    from ui.equipment.equipment_registry import EquipmentRegistry

    registry = EquipmentRegistry.create_default()
    assert registry.require("line").display_name == "Transmission Line"
    assert registry.require("cable").display_name == "Power Cable"
