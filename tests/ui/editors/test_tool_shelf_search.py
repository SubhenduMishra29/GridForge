from __future__ import annotations

from ui.core.qt import QLabel
from ui.editors.common.tool_shelf import ToolShelf
from ui.tools.tool_definition import ToolDefinition


def test_tool_shelf_search_filters_canonical_definitions_and_restores_matches(qapp):
    definitions = (
        ToolDefinition(
            tool_id="breaker",
            display_name="Circuit Breaker",
            description="Switchgear protection device",
            category="Switchgear",
            editor_types=("sld",),
        ),
        ToolDefinition(
            tool_id="power_cable",
            display_name="Power Cable",
            description="Modeled conductor asset",
            category="Conductors",
            editor_types=("sld",),
        ),
        ToolDefinition(
            tool_id="current_transformer",
            display_name="Current Transformer",
            description="Measurement instrument",
            category="Measurements",
            editor_types=("sld",),
        ),
    )
    shelf = ToolShelf(definitions=definitions, editor_type="sld", compact_mode=True)
    shelf.resize(132, 420)
    shelf.show()
    qapp.processEvents()
    assert shelf.minimumWidth() >= 132
    assert shelf._search_edit.width() >= shelf._search_edit.minimumWidth() >= 112
    assert shelf._search_edit.minimumWidth() >= 112
    assert not shelf._search_edit.isHidden()
    assert shelf._search_edit.accessibleName() == "Search electrical symbols and engineering tools"
    shelf._search_edit.setText("switchgear")

    assert tuple(shelf._buttons) == ("breaker",)
    assert shelf._buttons["breaker"].toolTip().startswith("Circuit Breaker")

    shelf._search_edit.setText("current transformer")
    assert tuple(shelf._buttons) == ("current_transformer",)

    shelf._search_edit.setText("no such equipment")
    assert not shelf._buttons
    empty_state = shelf._content_widget.findChild(QLabel, "GridForgeToolShelfEmpty")
    assert empty_state is not None

    shelf._search_edit.clear()
    assert set(shelf._buttons) == {"breaker", "power_cable", "current_transformer"}
    shelf.close()
    shelf.deleteLater()
    qapp.processEvents()
