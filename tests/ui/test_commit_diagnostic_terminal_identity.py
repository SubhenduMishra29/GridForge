"""Regression coverage for identity-bearing DraftNetwork commit diagnostics."""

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
