from __future__ import annotations

from ui.core.qt import QSplitter, QWidget
from ui.editors.sld.sld_editor import SLDEditor


def test_sld_workbench_uses_independent_tool_explorer_canvas_and_inspector_columns(qapp):
    editor = SLDEditor(
        canvas=QWidget(),
        tool_shelf=QWidget(),
        explorer=QWidget(),
        inspector=QWidget(),
        diagnostics=QWidget(),
    )
    editor.resize(1600, 1000)
    editor.show()
    qapp.processEvents()

    body = editor._region_splitters["body"]
    assert isinstance(body, QSplitter)
    assert body.count() == 4
    assert body.widget(0) is editor.region_widget("tool_shelf")
    assert body.widget(1) is editor.region_widget("explorer")
    assert body.widget(2) is editor._region_splitters["center"]
    assert body.widget(3) is editor._region_splitters["sidebar"]

    sizes = body.sizes()
    assert len(sizes) == 4
    assert sizes[0] > 0  # Dedicated tool rail.
    assert sizes[1] > 0  # Independently resizable explorer.
    assert sizes[2] > 0  # Canvas remains the dominant center column.
    assert sizes[3] > 0  # Inspector remains independently resizable.

    editor.set_region_visible("explorer", False)
    qapp.processEvents()
    hidden_sizes = body.sizes()
    assert hidden_sizes[1] == 0
    assert hidden_sizes[0] > 0
    assert hidden_sizes[2] > 0
    assert hidden_sizes[3] > 0  # Inspector remains independently available.


    editor.set_region_visible("explorer", True)
    qapp.processEvents()
    restored_sizes = body.sizes()
    assert restored_sizes[1] > 0
    assert restored_sizes[0] > 0
    assert restored_sizes[2] > 0
    assert restored_sizes[3] > 0


    editor.close()
    editor.deleteLater()
    qapp.processEvents()
