"""Regression coverage for cross-workspace diagnostics region composition."""

from ui.core.qt import QWidget
from ui.editors.control.control_editor import ControlEditor
from ui.editors.protection.protection_editor import ProtectionEditor
from ui.editors.study.study_editor import StudyEditor


def test_control_editor_exposes_diagnostics_region_without_placeholder_visibility(qapp):
    editor = ControlEditor(surface=QWidget())
    assert editor.region_widget("diagnostics") is not None
    assert editor.region_widget("diagnostics").isHidden()
    assert editor.region_widget("status") is not None
    assert editor.region_widget("status").isHidden()


def test_protection_editor_keeps_diagnostics_and_status_regions_addressable(qapp):
    editor = ProtectionEditor(surface=QWidget())
    assert editor.region_widget("diagnostics") is not None
    assert editor.region_widget("diagnostics").isHidden()
    assert editor.region_widget("status") is not None
    assert editor.region_widget("status").isHidden()


def test_study_editor_keeps_diagnostics_and_status_regions_addressable(qapp):
    editor = StudyEditor(surface=QWidget())
    assert editor.region_widget("diagnostics") is not None
    assert editor.region_widget("diagnostics").isHidden()
    assert editor.region_widget("status") is not None
    assert editor.region_widget("status").isHidden()
