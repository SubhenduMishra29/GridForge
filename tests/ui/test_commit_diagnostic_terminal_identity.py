"""Regression coverage for DraftNetwork commit-diagnostic selection identity."""

from types import SimpleNamespace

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


def test_draft_terminal_diagnostic_uses_renderer_selection_identity(monkeypatch):
    monkeypatch.setattr(default_panels, "QListWidgetItem", _DiagnosticItem)
    diagnostic_list = _DiagnosticList()
    panel = SimpleNamespace(_commit_diagnostics=diagnostic_list)

    default_panels.PropertiesPanelWidget._show_commit_diagnostics(
        panel,
        ({
            "message": "Breaker — terminal A is not connected",
            "object_id": "draft-breaker-17",
            "terminal_role": "A",
            "domain": "default",
        },),
    )

    assert diagnostic_list.visible is True
    assert diagnostic_list.count() == 1
    assert diagnostic_list.items[0].data(33) == (
        "draft-breaker-17",
        "DRAFT_TERMINAL",
        "A",
    )
    assert diagnostic_list.items[0].data(34) == "terminal"


def test_draft_terminal_diagnostic_navigates_through_terminal_domain(monkeypatch):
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
            "message": "Transformer — terminal HV is not connected",
            "object_id": "draft-transformer-4",
            "terminal_role": "HV",
            "domain": "default",
        },),
    )
    default_panels.PropertiesPanelWidget._navigate_commit_diagnostic(
        panel, diagnostic_list.items[0]
    )

    assert selected == [
        (("draft-transformer-4", "DRAFT_TERMINAL", "HV"), "terminal")
    ]
