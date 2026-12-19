import pytest

from ui.workspace.area import AreaDefinition
from ui.workspace.editor import EditorDefinition
from ui.workspace.region import RegionDefinition
from ui.workspace.workspace_controller import WorkspaceController
from ui.workspace.document import Document
from ui.workspace.project import Project
from ui.workspace.project_workspace import ProjectWorkspaceLifecycle
from ui.workspace.workspace_definition import WorkspaceDefinition
from ui.workspace.workspace_layout import WorkspaceLayout
from ui.workspace.workspace_manager import WorkspaceManager
from ui.workspace.workspace_realizer import WorkspaceRealizer, WorkspaceRealizationError


class _Host:
    def __init__(self) -> None:
        self.activations = []
        self.deactivated = 0
        self.fail_editor_ids = set()
        self.fail_deactivate = False
        self.active_area_id = None
        self.maximized_area_id = None

    def activate(self, editor_id, *, area=None, region_id=None, context=None):
        if editor_id in self.fail_editor_ids:
            raise RuntimeError(f"failed editor: {editor_id}")
        self.activations.append((editor_id, area.area_id, region_id, context))
        self.active_area_id = area.area_id
        if self.maximized_area_id is not None and self.maximized_area_id != area.area_id:
            self.maximized_area_id = None

    def set_area_maximized(self, area_id, maximized):
        if maximized and self.active_area_id != area_id:
            raise RuntimeError("cannot maximize an inactive area")
        self.maximized_area_id = area_id if maximized else None

    def deactivate(self):
        self.deactivated += 1
        self.active_area_id = None
        self.maximized_area_id = None
        if self.fail_deactivate:
            raise RuntimeError("editor host teardown failed")


def _workspace(workspace_id: str) -> WorkspaceDefinition:
    editor = EditorDefinition(
        editor_id=f"{workspace_id}-editor",
        editor_type=workspace_id,
        title=f"{workspace_id.title()} Editor",
        regions=(RegionDefinition("canvas", "canvas"),),
    )
    area = AreaDefinition(f"main-{workspace_id}", editor, metadata={"role": "main"})
    return WorkspaceDefinition(workspace_id, f"{workspace_id.title()} Workspace", (area,))


def test_workspace_switch_keeps_manager_and_realizer_identity_in_sync():
    host = _Host()
    manager = WorkspaceManager(
        {"sld": _workspace("sld"), "control": _workspace("control")},
        default_workspace_id="sld",
    )
    realizer = WorkspaceRealizer(editor_host=host)
    controller = WorkspaceController(manager=manager, realizer=realizer)

    controller.activate("sld")
    controller.activate("control")

    assert controller.active_workspace_id == "control"
    assert controller.state.workspace_id == "control"
    assert controller.realized_workspace_id == "control"


def test_apply_layout_passes_the_active_workspace_identity():
    host = _Host()
    manager = WorkspaceManager({"sld": _workspace("sld")}, default_workspace_id="sld")
    realizer = WorkspaceRealizer(editor_host=host)
    controller = WorkspaceController(manager=manager, realizer=realizer)
    controller.activate("sld")

    candidate = WorkspaceLayout.from_areas(manager.state.layout.areas)
    controller.apply_layout(candidate)

    assert host.activations[-1][3].workspace == "sld"
    assert controller.realized_workspace_id == controller.active_workspace_id == "sld"


def test_failed_switch_restores_previous_realized_workspace():
    host = _Host()
    manager = WorkspaceManager(
        {"sld": _workspace("sld"), "control": _workspace("control")},
        default_workspace_id="sld",
    )
    realizer = WorkspaceRealizer(editor_host=host)
    controller = WorkspaceController(manager=manager, realizer=realizer)
    controller.activate("sld")

    host.fail_editor_ids.add("control-editor")
    try:
        controller.activate("control")
    except RuntimeError:
        pass
    else:
        raise AssertionError("control activation should fail")

    assert controller.active_workspace_id == "sld"
    assert controller.state.workspace_id == "sld"
    assert controller.realized_workspace_id == "sld"


def test_focus_area_context_retains_workspace_and_discipline():
    host = _Host()
    manager = WorkspaceManager({"control": _workspace("control")}, default_workspace_id="control")
    realizer = WorkspaceRealizer(editor_host=host)
    controller = WorkspaceController(manager=manager, realizer=realizer)
    controller.activate("control")

    realizer.focus_area("main-control")

    context = host.activations[-1][3]
    assert context.workspace == "control"
    assert context.area.area_id == "main-control"
    assert context.editor.editor_type == "control"
    assert context.region.region_id == "canvas"
    assert context.engineering.discipline == "control"


def test_focus_area_uses_first_visible_region_when_canvas_is_absent():
    editor = EditorDefinition(
        editor_id="overview-editor",
        editor_type="overview",
        title="Overview Editor",
        regions=(RegionDefinition("overview", "overview"),),
    )
    area = AreaDefinition("overview-area", editor, metadata={"role": "main"})
    definition = WorkspaceDefinition("overview", "Overview Workspace", (area,))
    host = _Host()
    manager = WorkspaceManager({"overview": definition}, default_workspace_id="overview")
    realizer = WorkspaceRealizer(editor_host=host)
    controller = WorkspaceController(manager=manager, realizer=realizer)

    controller.activate("overview")
    realizer.focus_area("overview-area")

    assert host.activations[-1][2] == "overview"
    assert realizer.focused_area_id == "overview-area"


def test_project_transition_rollback_restores_focused_and_maximized_area():
    host = _Host()
    manager = WorkspaceManager(
        {"sld": _workspace("sld"), "control": _workspace("control")},
        default_workspace_id="sld",
    )
    realizer = WorkspaceRealizer(editor_host=host)
    controller = WorkspaceController(manager=manager, realizer=realizer)
    lifecycle = ProjectWorkspaceLifecycle(controller)
    lifecycle.new_project(
        Project("sld-project"),
        document=Document("sld-document", "sld", project_id="sld-project"),
        workspace_id="sld",
    )
    realizer.focus_area("main-sld")
    realizer.maximize_area("main-sld")

    host.fail_editor_ids.add("control-editor")
    with pytest.raises(RuntimeError, match="failed editor: control-editor"):
        lifecycle.open_project(
            Project("control-project"),
            document=Document("control-document", "sld", project_id="control-project"),
            workspace_id="control",
        )

    assert lifecycle.project.project_id == "sld-project"
    assert lifecycle.document.document_id == "sld-document"
    assert controller.active_workspace_id == "sld"
    assert realizer.realized_workspace_id == "sld"
    assert realizer.focused_area_id == "main-sld"
    assert host.active_area_id == "main-sld"
    assert host.maximized_area_id == "main-sld"


def test_manager_commit_failure_rolls_back_realized_workspace_and_presentation():
    host = _Host()
    manager = WorkspaceManager(
        {"sld": _workspace("sld"), "control": _workspace("control")},
        default_workspace_id="sld",
    )
    realizer = WorkspaceRealizer(editor_host=host)
    controller = WorkspaceController(manager=manager, realizer=realizer)
    controller.activate("sld")
    realizer.focus_area("main-sld")
    realizer.maximize_area("main-sld")

    def fail_commit(state):
        raise RuntimeError("manager commit rejected")

    manager.commit = fail_commit
    with pytest.raises(RuntimeError, match="manager commit rejected"):
        controller.activate("control")

    assert controller.active_workspace_id == "sld"
    assert controller.state.workspace_id == "sld"
    assert controller.realized_workspace_id == "sld"
    assert realizer.focused_area_id == "main-sld"
    assert host.active_area_id == "main-sld"
    assert host.maximized_area_id == "main-sld"


def test_failed_workspace_switch_restores_previous_focus_and_maximization():
    host = _Host()
    manager = WorkspaceManager(
        {"sld": _workspace("sld"), "control": _workspace("control")},
        default_workspace_id="sld",
    )
    realizer = WorkspaceRealizer(editor_host=host)
    controller = WorkspaceController(manager=manager, realizer=realizer)
    controller.activate("sld")
    realizer.focus_area("main-sld")
    realizer.maximize_area("main-sld")

    host.fail_editor_ids.add("control-editor")
    with pytest.raises(RuntimeError, match="failed editor: control-editor"):
        controller.activate("control")

    assert controller.active_workspace_id == "sld"
    assert controller.realized_workspace_id == "sld"
    assert realizer.focused_area_id == "main-sld"
    assert host.active_area_id == "main-sld"
    assert host.maximized_area_id == "main-sld"


def test_failed_switch_and_failed_restore_clear_untrusted_realization_identity():
    host = _Host()
    manager = WorkspaceManager(
        {"sld": _workspace("sld"), "control": _workspace("control")},
        default_workspace_id="sld",
    )
    realizer = WorkspaceRealizer(editor_host=host)
    controller = WorkspaceController(manager=manager, realizer=realizer)
    controller.activate("sld")

    host.fail_editor_ids.update({"control-editor", "sld-editor"})
    with pytest.raises(
        WorkspaceRealizationError,
        match="previous editor state could not be restored",
    ):
        controller.activate("control")

    # The logical manager retains its last committed workspace, but the
    # realizer must not claim that the editor host still displays it.
    assert controller.active_workspace_id == "sld"
    assert controller.state.workspace_id == "sld"
    assert controller.realized_workspace_id is None
    assert controller.realized_layout is None
    assert host.deactivated == 1


def test_failed_host_teardown_clears_realization_and_allows_later_retry():
    host = _Host()
    manager = WorkspaceManager({"sld": _workspace("sld")}, default_workspace_id="sld")
    realizer = WorkspaceRealizer(editor_host=host)
    controller = WorkspaceController(manager=manager, realizer=realizer)
    controller.activate("sld")

    host.fail_deactivate = True
    with pytest.raises(RuntimeError, match="editor host teardown failed"):
        controller.deactivate()

    # The logical workspace remains committed, but the failed host teardown
    # must not leave stale realization metadata behind.
    assert controller.active_workspace_id == "sld"
    assert controller.realized_workspace_id is None
    assert controller.realized_layout is None

    host.fail_deactivate = False
    controller.activate("sld")
    assert controller.active_workspace_id == "sld"
    assert controller.realized_workspace_id == "sld"
    assert controller.realized_layout is not None
