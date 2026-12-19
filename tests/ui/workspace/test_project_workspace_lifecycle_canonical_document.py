from types import SimpleNamespace

import pytest

from core.application import Application
from core.application.bootstrap import create_application
from core.network.network import Network
from core.application.project import ProjectContext
from ui.sld.sld_document import SLDDocument
from ui.workspace.project import Project
from ui.workspace.project_workspace import ProjectWorkspaceLifecycle
from ui.workspace.view_manager import ViewRecord
from ui.workspace.project_workspace_adapter import ProjectWorkspaceApplicationAdapter
from ui.workspace.workspace_controller import WorkspaceController


class _ApplicationStub(Application):
    def new_project(self, name="Untitled Project", *, project_id=None):
        return ProjectContext(project_id=project_id or "project-1", name=name, path=None)


class _WorkspaceControllerStub(WorkspaceController):
    def __init__(self):
        self._workspace_id = None
        self._manager = type("Manager", (), {"active_workspace_id": None, "clear_active": lambda self: None, "state": type("State", (), {"active_workspace_id": None})()})()
        self._realizer = type("Realizer", (), {"realized_layout": None, "focused_area_id": None, "editor_host": type("EditorHost", (), {"maximized_area_id": None})(), "clear_realization": lambda self: None})()

    @property
    def active_workspace_id(self):
        return self._workspace_id

    def activate_default(self):
        self._workspace_id = "sld"

    def deactivate(self):
        self._workspace_id = None


def test_new_project_uses_supplied_document_without_replacement():
    lifecycle = ProjectWorkspaceLifecycle(_WorkspaceControllerStub())
    adapter = ProjectWorkspaceApplicationAdapter(create_application(Network()), lifecycle)
    document = SLDDocument(
        document_id="sld-document",
        project_id="project-1",
        name="GridForge SLD",
    )

    adapter.new_project(
        name="GridForge Project",
        project_id="project-1",
        document=document,
    )

    assert lifecycle.document is document
    assert lifecycle.document.project_id == "project-1"
    assert lifecycle.document.document_type == "sld"



def test_collection_deserializer_uses_configured_symbol_presentation_factory(monkeypatch):
    factory = lambda identifier: {"identifier": identifier}
    captured = {}

    def from_dict(cls, data, *, default_symbol_presentation_factory=None):
        captured["factory"] = default_symbol_presentation_factory
        return SLDDocument(
            document_id=data["document_id"],
            project_id=data["project_id"],
        )

    monkeypatch.setattr(SLDDocument, "from_dict", classmethod(from_dict))
    lifecycle = ProjectWorkspaceLifecycle(_WorkspaceControllerStub())
    adapter = ProjectWorkspaceApplicationAdapter(
        create_application(Network()),
        lifecycle,
        default_symbol_presentation_factory=factory,
    )
    adapter.new_project(name="GridForge Project", project_id="project-1")

    payload = SLDDocument(
        document_id="restored-sld",
        project_id="project-1",
        name="Restored SLD",
    ).to_dict()
    collection_deserializer = adapter.project_lifecycle._presentation_collection_deserializer
    restored = collection_deserializer({
        "documents": [payload],
        "active_document_id": "restored-sld",
    })

    assert captured["factory"] is factory
    assert restored.active_document.document_id == "restored-sld"


def test_failed_workspace_bridge_restores_application_and_workspace_identity():
    application = create_application(Network())
    lifecycle = ProjectWorkspaceLifecycle(_WorkspaceControllerStub())
    adapter = ProjectWorkspaceApplicationAdapter(application, lifecycle)
    original_context = application.project_lifecycle.context
    original_presentation = application.presentation

    def fail_activation(_document):
        raise RuntimeError("workspace bridge activation failed")

    adapter.configure_presentation_activation_bridge(fail_activation)

    with pytest.raises(RuntimeError, match="workspace bridge activation failed"):
        adapter.new_project(name="Candidate Project", project_id="candidate-project")

    assert application.project_lifecycle.context is original_context
    assert application.presentation is original_presentation
    assert lifecycle.project is None
    assert lifecycle.document is None
    assert lifecycle.documents.documents() == ()
    assert lifecycle.active_view is None
    assert lifecycle.state.workspace_id is None
    assert lifecycle.state.view_id is None


def test_activate_document_registers_and_activates_new_document():
    lifecycle = ProjectWorkspaceLifecycle(_WorkspaceControllerStub())
    first = SLDDocument(
        document_id="first-sld",
        project_id="project-1",
        name="First SLD",
    )
    lifecycle.new_project(
        Project(project_id="project-1", name="GridForge Project"),
        document=first,
    )
    second = SLDDocument(
        document_id="second-sld",
        project_id="project-1",
        name="Second SLD",
    )

    state = lifecycle.activate_document(second)

    assert lifecycle.documents.get("second-sld") is second
    assert lifecycle.document is second
    assert state.active_document_id == "second-sld"


def test_removing_active_document_selects_a_view_for_the_new_active_document():
    lifecycle = ProjectWorkspaceLifecycle(_WorkspaceControllerStub())
    first = SLDDocument(
        document_id="document-A",
        project_id="project-1",
        name="Document A",
    )
    lifecycle.new_project(
        Project(project_id="project-1", name="GridForge Project"),
        document=first,
    )
    second = lifecycle.create_document("sld", name="Document B", document_id="document-B")
    third = lifecycle.create_document("sld", name="Document C", document_id="document-C")

    # Deliberately make view order differ from document registration order.
    lifecycle.add_view(ViewRecord("view-C", third.document_id))
    lifecycle.add_view(ViewRecord("view-B", second.document_id))
    lifecycle.add_view(ViewRecord("view-A", first.document_id))
    lifecycle.views.activate("view-A")

    lifecycle.remove_document("document-A")

    assert lifecycle.document is second
    assert lifecycle.state.active_document_id == "document-B"
    assert lifecycle.active_view is not None
    assert lifecycle.active_view.view_id == "view-B"
    assert lifecycle.active_view.document_id == lifecycle.document.document_id


def test_removing_active_document_clears_view_when_next_document_has_no_view():
    lifecycle = ProjectWorkspaceLifecycle(_WorkspaceControllerStub())
    first = SLDDocument(
        document_id="document-A",
        project_id="project-1",
        name="Document A",
    )
    lifecycle.new_project(
        Project(project_id="project-1", name="GridForge Project"),
        document=first,
    )
    lifecycle.add_view(ViewRecord("view-A", first.document_id))
    lifecycle.create_document("sld", name="Document B", document_id="document-B")
    lifecycle.views.activate("view-A")

    lifecycle.remove_document("document-A")

    assert lifecycle.document.document_id == "document-B"
    assert lifecycle.active_view is None
    assert lifecycle.state.view_id is None


def test_replacing_inactive_document_preserves_active_document_and_view():
    lifecycle = ProjectWorkspaceLifecycle(_WorkspaceControllerStub())
    active = SLDDocument("active-document", project_id="project-1", name="Active")
    inactive = SLDDocument("inactive-document", project_id="project-1", name="Inactive")
    lifecycle.new_project(Project(project_id="project-1", name="GridForge Project"), document=active)
    lifecycle.create_document(
        "sld", name="Inactive", document_id=inactive.document_id,
        factory=lambda *_: inactive,
    )
    lifecycle.add_view(ViewRecord("active-view", active.document_id))
    lifecycle.add_view(ViewRecord("inactive-view", inactive.document_id))
    lifecycle.views.activate("active-view")

    replacement = SLDDocument(
        "inactive-document", project_id="project-1", name="Inactive replacement"
    )
    lifecycle.replace_document(replacement)

    assert lifecycle.documents.get("inactive-document") is replacement
    assert lifecycle.document is active
    assert lifecycle.active_view is not None
    assert lifecycle.active_view.view_id == "active-view"


def test_replacing_active_document_preserves_its_active_view():
    lifecycle = ProjectWorkspaceLifecycle(_WorkspaceControllerStub())
    active = SLDDocument("active-document", project_id="project-1", name="Active")
    lifecycle.new_project(Project(project_id="project-1", name="GridForge Project"), document=active)
    lifecycle.add_view(ViewRecord("active-view", active.document_id))
    replacement = SLDDocument(
        "active-document", project_id="project-1", name="Active replacement"
    )

    lifecycle.replace_document(replacement)

    assert lifecycle.document is replacement
    assert lifecycle.active_view is not None
    assert lifecycle.active_view.view_id == "active-view"


def test_adapter_replacing_inactive_document_does_not_switch_application_presentation():
    lifecycle = ProjectWorkspaceLifecycle(_WorkspaceControllerStub())
    active = SLDDocument("active-document", project_id="project-1", name="Active")
    inactive = SLDDocument("inactive-document", project_id="project-1", name="Inactive")
    lifecycle.new_project(Project(project_id="project-1", name="GridForge Project"), document=active)
    lifecycle.add_view(ViewRecord("active-view", active.document_id))
    lifecycle.create_document(
        "sld", name="Inactive", document_id=inactive.document_id,
        factory=lambda *_: inactive,
    )
    calls = []
    bridge_calls = []
    adapter = object.__new__(ProjectWorkspaceApplicationAdapter)
    adapter._lifecycle = lifecycle
    adapter._application = SimpleNamespace(activate_presentation=lambda doc: calls.append(doc))
    adapter._document_transition_guard = None
    adapter._presentation_activation_bridge = lambda doc: bridge_calls.append(doc)
    adapter._document_collection_dirty = False
    adapter._publish = lambda *args: None
    adapter._recover_independently = lambda *args, **kwargs: None
    adapter._restore_interaction_after_failure = lambda *args, **kwargs: None

    replacement = SLDDocument(
        "inactive-document", project_id="project-1", name="Inactive replacement"
    )
    adapter.replace_document(replacement)

    assert lifecycle.document is active
    assert calls == []
    assert bridge_calls == []

def test_transition_rollback_restores_manager_owned_document_dirty_state():
    lifecycle = ProjectWorkspaceLifecycle(_WorkspaceControllerStub())
    first = SLDDocument("document-A", project_id="project-1", name="A")
    second = SLDDocument("document-B", project_id="project-1", name="B")
    lifecycle.new_project(Project(project_id="project-1", name="GridForge Project"), document=first)
    lifecycle.create_document(
        "sld", name="B", document_id=second.document_id,
        factory=lambda *_: second,
    )

    # Reordering marks a document dirty in DocumentManager without changing
    # Document.modified, so a rollback cannot reconstruct this from the
    # document objects alone.
    lifecycle.documents.move("document-B", 0, mark_dirty=True)
    assert lifecycle.documents.is_dirty("document-B")
    assert not second.modified
    snapshot = lifecycle.capture_transition_state()

    lifecycle.documents.mark_clean("document-B")
    assert not lifecycle.documents.is_dirty("document-B")

    lifecycle.restore_last_state(snapshot)

    assert lifecycle.documents.is_dirty("document-B")
    assert not second.modified




def test_replacing_document_preserves_manager_owned_dirty_state():
    lifecycle = ProjectWorkspaceLifecycle(_WorkspaceControllerStub())
    first = SLDDocument("document-A", project_id="project-1", name="A")
    second = SLDDocument("document-B", project_id="project-1", name="B")
    lifecycle.new_project(Project(project_id="project-1", name="GridForge Project"), document=first)
    lifecycle.create_document(
        "sld", name="B", document_id=second.document_id,
        factory=lambda *_: second,
    )

    lifecycle.documents.move("document-B", 0, mark_dirty=True)
    assert lifecycle.documents.is_dirty("document-B")
    assert not second.modified

    replacement = SLDDocument(
        "document-B", project_id="project-1", name="B replacement"
    )
    lifecycle.replace_document(replacement)

    assert lifecycle.documents.get("document-B") is replacement
    assert lifecycle.documents.is_dirty("document-B")
    assert not replacement.modified
