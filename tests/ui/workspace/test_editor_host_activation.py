from types import SimpleNamespace

import pytest

from ui.core.qt import QWidget
from ui.editors.common.editor_host import EngineeringEditorHost


class _EditorWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.deactivation_count = 0

    def region_widget(self, region_id):
        return self if region_id == "canvas" else None

    def deactivate_workspace(self):
        self.deactivation_count += 1


def _context(editor_id, area_id, workspace_id):
    return SimpleNamespace(
        editor=SimpleNamespace(editor_id=editor_id),
        area=SimpleNamespace(area_id=area_id),
        region=SimpleNamespace(region_id="canvas"),
        workspace=workspace_id,
    )


def test_invalid_candidate_does_not_deactivate_current_editor(qapp):
    host = EngineeringEditorHost()
    current = _EditorWidget()
    candidate = _EditorWidget()
    host.register_editor("current", current)
    host.register_editor("candidate", candidate)

    current_area = SimpleNamespace(area_id="current-area")
    host.activate(
        "current",
        area=current_area,
        region_id="canvas",
        context=_context("current", "current-area", "sld"),
    )

    with pytest.raises(ValueError, match="does not match"):
        host.activate(
            "candidate",
            area=SimpleNamespace(area_id="candidate-area"),
            region_id="canvas",
            context=_context("different-editor-id", "candidate-area", "control"),
        )

    assert current.deactivation_count == 0
    assert host.active_editor_id == "current"
    assert host.active_area.area_id == "current-area"
    assert host.editor_context.workspace == "sld"
