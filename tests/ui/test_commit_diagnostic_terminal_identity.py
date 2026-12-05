"""Regression coverage for identity-bearing DraftNetwork commit diagnostics."""

from types import SimpleNamespace, MappingProxyType

import ui.panels.default_panels as default_panels


class _DiagnosticItem:
    def __init__(self, message):
        self.message = message
        self.data_values = {}
        self.tooltip = ""

    def setData(self, role, value):
        self.data_values[role] = value

    def setToolTip(self, value):
        self.tooltip = value

    def data(self, role):
        return self.data_values.get(role)


class _DiagnosticList:
    def __init__(self):
        self.items = []
        self.visible = False

    def clear(self):
        self.items.clear()

    def addItem(self, item):
        self.items.append(item)

    def setVisible(self, value):
        self.visible = bool(value)

    def count(self):
        return len(self.items)


def _draft():
    return {
        "equipment": [{
            "draft_id": "draft-breaker-17",
            "equipment_type": "breaker",
            "display_name": "Breaker 17",
            "required_connection_terminals": ("A", "B"),
        }],
        "connections": [{
            "source": {
                "kind": "terminal",
                "scope": "draft",
                "object_id": "draft-breaker-17",
                "equipment_type": "breaker",
                "terminal_role": "A",
            },
            "target": {"kind": "junction", "object_id": "junction-1"},
        }],
    }


def test_required_terminal_diagnostics_retain_stable_equipment_and_role():
    diagnostics = default_panels.PropertiesPanelWidget._draft_required_connection_errors(_draft())

    assert len(diagnostics) == 1
    assert diagnostics[0]["object_id"] == "draft-breaker-17"
    assert diagnostics[0]["terminal_role"] == "B"
    assert diagnostics[0]["domain"] == "terminal"
    assert "terminal 'B' is not connected" in diagnostics[0]["message"]


def test_required_terminal_diagnostic_uses_exact_draft_marker_identity(monkeypatch):
    monkeypatch.setattr(default_panels, "QListWidgetItem", _DiagnosticItem)
    diagnostic_list = _DiagnosticList()
    panel = SimpleNamespace(_commit_diagnostics=diagnostic_list)

    default_panels.PropertiesPanelWidget._show_commit_diagnostics(
        panel,
        ({
            "message": "Breaker 17 — terminal B is not connected",
            "object_id": "draft-breaker-17",
            "terminal_role": "B",
            "domain": "terminal",
        },),
    )

    assert diagnostic_list.visible is True
    assert diagnostic_list.items[0].data(33) == (
        "draft-breaker-17", "DRAFT_TERMINAL", "B"
    )
    assert diagnostic_list.items[0].data(34) == "terminal"


def test_required_terminal_diagnostic_selects_through_terminal_domain(monkeypatch):
    monkeypatch.setattr(default_panels, "QListWidgetItem", _DiagnosticItem)
    selected = []
    diagnostic_list = _DiagnosticList()
    panel = SimpleNamespace(
        _commit_diagnostics=diagnostic_list,
        _sld_selection_manager=SimpleNamespace(
            select_single=lambda identity, domain="default": selected.append((identity, domain))
        ),
        _validation_label=None,
    )
    default_panels.PropertiesPanelWidget._show_commit_diagnostics(
        panel,
        ({
            "message": "Breaker 17 — terminal B is not connected",
            "object_id": "draft-breaker-17",
            "terminal_role": "B",
            "domain": "terminal",
        },),
    )

    default_panels.PropertiesPanelWidget._navigate_commit_diagnostic(
        panel, diagnostic_list.items[0]
    )

    assert selected == [(
        ("draft-breaker-17", "DRAFT_TERMINAL", "B"), "terminal"
    )]

class _DiagnosticButton:
    def __init__(self):
        self.enabled = None
        self.text = ""

    def setEnabled(self, value):
        self.enabled = bool(value)

    def setText(self, value):
        self.text = str(value)


class _DiagnosticLabel:
    def __init__(self):
        self.text = ""
        self.properties = {}

    def setText(self, value):
        self.text = str(value)

    def setProperty(self, key, value):
        self.properties[key] = value


def test_application_connection_diagnostic_navigates_connection_domain(monkeypatch):
    monkeypatch.setattr(default_panels, "QListWidgetItem", _DiagnosticItem)
    selected = []
    diagnostic_list = _DiagnosticList()
    panel = SimpleNamespace(
        _commit_diagnostics=diagnostic_list,
        _sld_selection_manager=SimpleNamespace(
            select_single=lambda identity, domain="default": selected.append((identity, domain))
        ),
        _validation_label=None,
    )
    diagnostic = MappingProxyType({
        "code": "DRAFT_DUPLICATE_CONNECTION_PAIR",
        "severity": "error",
        "message": "Draft wire wire-17 duplicates an existing endpoint pair.",
        "object_id": "wire-17",
        "domain": "connection",
        "connection_id": "wire-17",
        "corrective_action": "Remove the duplicate wire or reconnect one endpoint.",
    })

    default_panels.PropertiesPanelWidget._show_commit_diagnostics(panel, (diagnostic,))
    default_panels.PropertiesPanelWidget._navigate_commit_diagnostic(
        panel, diagnostic_list.items[0]
    )

    assert diagnostic_list.items[0].data(33) == "wire-17"
    assert diagnostic_list.items[0].data(34) == "connection"
    assert selected == [("wire-17", "connection")]
    assert "reconnect" in diagnostic_list.items[0].tooltip.lower()


def test_application_diagnostics_persist_only_for_the_same_document_snapshot(monkeypatch):
    monkeypatch.setattr(default_panels, "QListWidgetItem", _DiagnosticItem)
    first_draft = {
        "project_id": "project-1",
        "activation_generation": 3,
        "equipment": [{"draft_id": "draft-breaker-1", "required_connection_terminals": ()}],
        "connections": [{"connection_id": "wire-17"}],
    }
    application = SimpleNamespace(
        presentation=SimpleNamespace(document_id="sld-1"),
        read_draft_network=lambda: application.current_draft,
        current_draft=first_draft,
    )
    diagnostic = MappingProxyType({
        "code": "DRAFT_DUPLICATE_CONNECTION_PAIR",
        "severity": "error",
        "message": "Duplicate endpoint pair.",
        "object_id": "wire-17",
        "domain": "connection",
        "connection_id": "wire-17",
    })
    button = _DiagnosticButton()
    label = _DiagnosticLabel()
    diagnostic_list = _DiagnosticList()
    panel = SimpleNamespace(
        _commit_network_button=button,
        _engineering_editor=object(),
        _application=application,
        _application_commit_diagnostics=(diagnostic,),
        _application_commit_diagnostic_snapshot=("sld-1", first_draft),
        _commit_diagnostics=diagnostic_list,
        _validation_label=label,
    )

    default_panels.PropertiesPanelWidget._refresh_commit_network_action(panel)
    assert button.enabled is False
    assert diagnostic_list.count() == 1

    application.current_draft = {
        "project_id": "project-1",
        "activation_generation": 3,
        "equipment": [{"draft_id": "draft-breaker-1", "required_connection_terminals": ()}],
        "connections": [],
    }
    default_panels.PropertiesPanelWidget._refresh_commit_network_action(panel)

    assert button.enabled is True
    assert diagnostic_list.count() == 0
    assert panel._application_commit_diagnostics == ()




def test_validation_error_from_application_is_projected_as_navigable_diagnostics(monkeypatch):
    from core.application.errors import ValidationError

    monkeypatch.setattr(default_panels, "QListWidgetItem", _DiagnosticItem)
    draft = {
        "project_id": "project-1",
        "activation_generation": 3,
        "equipment": [{"draft_id": "draft-breaker-1", "required_connection_terminals": ()}],
        "connections": [{"connection_id": "wire-17"}],
    }
    application = SimpleNamespace(
        presentation=SimpleNamespace(document_id="sld-1"),
        read_draft_network=lambda: draft,
    )
    diagnostic = {
        "code": "DRAFT_DUPLICATE_CONNECTION_PAIR",
        "severity": "error",
        "message": "Draft wire wire-17 duplicates an endpoint pair.",
        "object_id": "wire-17",
        "domain": "connection",
        "connection_id": "wire-17",
        "corrective_action": "Reconnect one endpoint.",
    }
    error = ValidationError(
        "DRAFT_VALIDATION_FAILED",
        "Draft validation failed: duplicate endpoint pair.",
        details={"diagnostics": (diagnostic,)},
    )

    def fail():
        raise error

    button = _DiagnosticButton()
    label = _DiagnosticLabel()
    diagnostic_list = _DiagnosticList()
    panel = SimpleNamespace(
        _abort_async_commit=lambda: None,
        _creation_controller=None,
        _commit_network_button=button,
        _engineering_editor=object(),
        _application=application,
        _validation_label=label,
        _commit_diagnostics=diagnostic_list,
    )

    default_panels.PropertiesPanelWidget._on_commit_future_completed(
        panel, SimpleNamespace(result=fail)
    )

    assert "duplicate endpoint pair" in label.text
    assert button.text == "Commit Network"
    assert button.enabled is False
    assert diagnostic_list.count() == 1
    assert diagnostic_list.items[0].data(33) == "wire-17"
    assert diagnostic_list.items[0].data(34) == "connection"
