from __future__ import annotations

from types import SimpleNamespace

from core.application.errors import ValidationError\nfrom ui.panels.default_panels import PropertiesPanelWidget


class _Button:
    def __init__(self) -> None:
        self.enabled = True

    def setEnabled(self, enabled: bool) -> None:
        self.enabled = enabled


class _Label:
    def __init__(self) -> None:
        self.value = "Current Inspector state"

    def setText(self, value: str) -> None:
        self.value = value


def _panel_with_target(target: object):
    button = _Button()
    label = _Label()
    panel = SimpleNamespace(
        logical_panel=SimpleNamespace(target=target),
        _apply_button=button,
        _validation_label=label,
    )
    return panel, button, label


def test_apply_success_does_not_overwrite_a_synchronously_refreshed_target():
    submitted_target = object()
    refreshed_target = object()
    panel, button, label = _panel_with_target(refreshed_target)

    PropertiesPanelWidget._complete_apply_success(panel, submitted_target)

    assert button.enabled is True
    assert label.value == "Current Inspector state"


def test_apply_success_finalizes_when_submitted_target_is_still_current():
    submitted_target = object()
    panel, button, label = _panel_with_target(submitted_target)

    PropertiesPanelWidget._complete_apply_success(panel, submitted_target)

    assert button.enabled is False
    assert label.value == "Engineering update accepted."



def test_application_validation_error_preserves_stable_code_and_category():
    panel, _button, label = _panel_with_target(object())
    error = ValidationError(
        "RATED_VOLTAGE_OUT_OF_RANGE",
        "Rated voltage is outside the equipment limits.",
    )

    PropertiesPanelWidget._present_application_error(panel, error)

    assert label.value == (
        "Engineering update rejected [RATED_VOLTAGE_OUT_OF_RANGE] "
        "(validation): Rated voltage is outside the equipment limits."
    )
    assert panel._validation_label is label
