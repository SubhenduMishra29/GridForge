from __future__ import annotations

import pytest

from ui.core.qt import QSplitter, QWidget
from ui.editors.sld.sld_editor import SLDEditor


@pytest.mark.parametrize("size", ((1024, 768), (1280, 800), (1920, 1080)))
def test_sld_workbench_regions_resize_and_restore_independently_at_supported_window_sizes(qapp, size):
    editor = SLDEditor(
        canvas=QWidget(),
        tool_shelf=QWidget(),
        explorer=QWidget(),
        inspector=QWidget(),
        diagnostics=QWidget(),
    )
    editor.resize(*size)
    editor.show()
    qapp.processEvents()

    body = editor._region_splitters["body"]
    assert isinstance(body, QSplitter)
    # Simulate engineer-adjusted splitter widths before visibility changes.
    body.setSizes([112, 160, 500, 180])
    qapp.processEvents()
    assert body.count() == 4
    assert body.widget(0) is editor.region_widget("tool_shelf")
    assert body.widget(1) is editor.region_widget("explorer")
    assert body.widget(2) is editor._region_splitters["center"]
    assert body.widget(3) is editor._region_splitters["sidebar"]

    sizes = body.sizes()
    assert len(sizes) == 4
    assert all(value > 0 for value in sizes)
    assert sizes[2] >= 420  # Canvas minimum drawing width is preserved at compact desktop size.
    assert sizes[2] > max(sizes[0], sizes[1], sizes[3])

    for region_id, splitter_index in (
        ("tool_shelf", 0),
        ("explorer", 1),
        ("sidebar", 3),
    ):
        button = editor._panel_buttons[region_id]
        assert button.isChecked()
        visible_size = body.sizes()[splitter_index]
        button.click()
        qapp.processEvents()
        hidden_sizes = body.sizes()
        assert hidden_sizes[splitter_index] == 0
        assert hidden_sizes[2] >= 420
        assert all(
            hidden_sizes[index] > 0
            for index in range(4)
            if index not in {splitter_index}
        )

        button.click()
        qapp.processEvents()
        restored_sizes = body.sizes()
        assert restored_sizes[splitter_index] > 0
        assert abs(restored_sizes[splitter_index] - visible_size) <= 2
        assert restored_sizes[2] >= 420
        assert button.isChecked()

    editor.close()
    editor.deleteLater()
    qapp.processEvents()
