from types import SimpleNamespace

import pytest

from ui.core.qt import QWidget
from ui.editors.common.editor_host import EngineeringEditorHost


class _EditorWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.deactivation_count = 0
        self.fail_configuration = False
        self.fail_context = False
        self.fail_deactivation = False
        self.fail_presentation = False
        self.presentation_maximized = False

    def region_widget(self, region_id):
        return self if region_id == "canvas" else None

    def apply_editor_definition(self, definition):
        if self.fail_configuration:
            raise RuntimeError("editor definition failed")

    def set_editor_context(self, context):
        if self.fail_context:
            raise RuntimeError("editor context failed")

    def deactivate_workspace(self):
        self.deactivation_count += 1
        if self.fail_deactivation:
            raise RuntimeError("editor teardown failed")

    def set_presentation_maximized(self, maximized):
        self.presentation_maximized = bool(maximized)
        if self.fail_presentation:
            raise RuntimeError("editor presentation failed")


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


@pytest.mark.parametrize(
    ("failure_attribute", "message"),
    [
        ("fail_configuration", "editor definition failed"),
        ("fail_context", "editor context failed"),
    ],
)
def test_candidate_preparation_failure_preserves_current_editor(
    qapp, failure_attribute, message
):
    host = EngineeringEditorHost()
    current = _EditorWidget()
    candidate = _EditorWidget()
    setattr(candidate, failure_attribute, True)
    host.register_editor("current", current)
    host.register_editor("candidate", candidate)

    current_area = SimpleNamespace(area_id="current-area")
    host.activate(
        "current",
        area=current_area,
        region_id="canvas",
        context=_context("current", "current-area", "sld"),
    )
    current_stack_widget = host._stack.currentWidget()

    with pytest.raises(RuntimeError, match=message):
        host.activate(
            "candidate",
            area=SimpleNamespace(area_id="candidate-area"),
            region_id="canvas",
            context=_context("candidate", "candidate-area", "control"),
        )

    assert current.deactivation_count == 0
    assert host._stack.currentWidget() is current_stack_widget
    assert host.active_editor_id == "current"
    assert host.active_area.area_id == "current-area"
    assert host.editor_context.workspace == "sld"



def test_failed_outgoing_teardown_invalidates_host_before_candidate_activation(qapp):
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
    current.fail_deactivation = True

    with pytest.raises(RuntimeError, match="editor teardown failed"):
        host.activate(
            "candidate",
            area=SimpleNamespace(area_id="candidate-area"),
            region_id="canvas",
            context=_context("candidate", "candidate-area", "control"),
        )

    assert current.deactivation_count == 1
    assert host.active_editor_id is None
    assert host.active_area is None
    assert host.editor_context is None
    assert host.active_region_widget is None
    assert host._stack.currentWidget() is None

    current.fail_deactivation = False
    host.activate(
        "candidate",
        area=SimpleNamespace(area_id="candidate-area"),
        region_id="canvas",
        context=_context("candidate", "candidate-area", "control"),
    )
    assert host.active_editor_id == "candidate"
    assert host.editor_context.workspace == "control"



def test_switching_area_restores_outgoing_maximized_editor(qapp):
    host = EngineeringEditorHost()
    outgoing = _EditorWidget()
    incoming = _EditorWidget()
    host.register_editor("outgoing", outgoing)
    host.register_editor("incoming", incoming)
    outgoing_area = SimpleNamespace(area_id="outgoing-area")
    incoming_area = SimpleNamespace(area_id="incoming-area")

    host.activate(
        "outgoing",
        area=outgoing_area,
        region_id="canvas",
        context=_context("outgoing", "outgoing-area", "sld"),
    )
    host.set_area_maximized("outgoing-area", True)

    host.activate(
        "incoming",
        area=incoming_area,
        region_id="canvas",
        context=_context("incoming", "incoming-area", "control"),
    )

    assert outgoing.presentation_maximized is False
    assert host.active_editor_id == "incoming"
    assert host.active_area.area_id == "incoming-area"
    assert host.maximized_area_id is None
    assert host.property("gridforge_area_maximized") is False


def test_switching_area_restores_maximized_presentation_within_same_editor(qapp):
    host = EngineeringEditorHost()
    editor = _EditorWidget()
    host.register_editor("shared", editor)
    first_area = SimpleNamespace(area_id="first-area")
    second_area = SimpleNamespace(area_id="second-area")

    host.activate(
        "shared",
        area=first_area,
        region_id="canvas",
        context=_context("shared", "first-area", "sld"),
    )
    host.set_area_maximized("first-area", True)

    host.activate(
        "shared",
        area=second_area,
        region_id="canvas",
        context=_context("shared", "second-area", "sld"),
    )

    assert editor.presentation_maximized is False
    assert host.active_area.area_id == "second-area"
    assert host.maximized_area_id is None
    assert host.property("gridforge_area_maximized") is False


def test_failed_outgoing_restore_blocks_area_switch_and_invalidates_maximize_flag(qapp):
    host = EngineeringEditorHost()
    outgoing = _EditorWidget()
    incoming = _EditorWidget()
    host.register_editor("outgoing", outgoing)
    host.register_editor("incoming", incoming)
    outgoing_area = SimpleNamespace(area_id="outgoing-area")

    host.activate(
        "outgoing",
        area=outgoing_area,
        region_id="canvas",
        context=_context("outgoing", "outgoing-area", "sld"),
    )
    host.set_area_maximized("outgoing-area", True)
    outgoing.fail_presentation = True

    with pytest.raises(RuntimeError, match="editor presentation failed"):
        host.activate(
            "incoming",
            area=SimpleNamespace(area_id="incoming-area"),
            region_id="canvas",
            context=_context("incoming", "incoming-area", "control"),
        )

    assert host.active_editor_id == "outgoing"
    assert host.active_area.area_id == "outgoing-area"
    assert host.maximized_area_id is None
    assert host.property("gridforge_area_maximized") is False


def test_deactivate_clears_maximized_host_property(qapp):
    host = EngineeringEditorHost()
    editor = _EditorWidget()
    host.register_editor("sld", editor)
    area = SimpleNamespace(area_id="main-area")
    host.activate(
        "sld",
        area=area,
        region_id="canvas",
        context=_context("sld", "main-area", "sld"),
    )
    host.set_area_maximized("main-area", True)

    host.deactivate()

    assert editor.presentation_maximized is False
    assert host.maximized_area_id is None
    assert host.property("gridforge_area_maximized") is False


def test_failed_maximize_callback_rolls_back_host_and_editor_presentation(qapp):
    host = EngineeringEditorHost()
    editor = _EditorWidget()
    host.register_editor("sld", editor)
    area = SimpleNamespace(area_id="main-area")
    host.activate(
        "sld",
        area=area,
        region_id="canvas",
        context=_context("sld", "main-area", "sld"),
    )
    editor.fail_presentation = True

    with pytest.raises(RuntimeError, match="editor presentation failed"):
        host.set_area_maximized("main-area", True)

    assert host.maximized_area_id is None
    assert host.property("gridforge_area_maximized") is False
    assert editor.presentation_maximized is False


def test_failed_restore_callback_does_not_publish_unmaximized_state(qapp):
    host = EngineeringEditorHost()
    editor = _EditorWidget()
    host.register_editor("sld", editor)
    area = SimpleNamespace(area_id="main-area")
    host.activate(
        "sld",
        area=area,
        region_id="canvas",
        context=_context("sld", "main-area", "sld"),
    )
    host.set_area_maximized("main-area", True)
    editor.fail_presentation = True

    with pytest.raises(RuntimeError, match="editor presentation failed"):
        host.set_area_maximized("main-area", False)

    # Host state is invalidated rather than claiming either presentation mode
    # after both the requested restore and its best-effort rollback failed.
    assert host.maximized_area_id is None
    assert host.property("gridforge_area_maximized") is False
