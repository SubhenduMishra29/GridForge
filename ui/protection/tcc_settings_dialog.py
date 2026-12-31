"""Editable IEC/IEEE settings dialog for one configured Protection TCC element."""

from __future__ import annotations

from math import isfinite
from typing import Any

from ui.core.qt import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleValidator,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
    Qt,
)
from ui.styling.presentation_style import resolve_style_tokens


class ProtectionTCCSettingsDialog(QDialog):
    """Edit one 51/51N characteristic through the canonical Application API.

    CT ratios and current-basis transformations are deliberately not edited here:
    those belong to commissioned measurement bindings and instrument provenance.
    """

    _CURVES = {
        "IEC": (
            ("SI", "Standard inverse"),
            ("VI", "Very inverse"),
            ("EI", "Extremely inverse"),
        ),
        "IEEE": (
            ("MODERATELY_INVERSE", "Moderately inverse"),
            ("VERY_INVERSE", "Very inverse"),
            ("EXTREMELY_INVERSE", "Extremely inverse"),
        ),
    }

    def __init__(
        self,
        *,
        application: Any,
        configuration: Any,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        if application is None or configuration is None:
            raise ValueError("Application and Protection configuration are required.")
        code = str(configuration.function_code).strip().upper()
        if code not in {"51", "51N"}:
            raise ValueError("TCC settings are available only for ANSI 51 and 51N.")
        self._application = application
        self._configuration = configuration
        self.setWindowTitle(f"Edit TCC — ANSI {code} — {configuration.element_id}")
        self.setAccessibleName("Protection time-current characteristic settings")
        self.setAccessibleDescription(
            "Edit pickup, IEC or IEEE inverse-time curve standard, curve family and time dial. "
            "Changes are committed through the Application protection configuration command."
        )
        tokens = resolve_style_tokens()
        settings = {item.key: item.value for item in configuration.settings}
        self._status = QLabel(
            "Settings are saved to the selected Protection function. "
            "Current scaling remains governed by commissioned measurement bindings.",
            self,
        )
        self._status.setWordWrap(True)
        self._status.setAccessibleName("TCC settings edit status")
        self._form = QFormLayout()
        self._pickup = QLineEdit(self)
        self._pickup.setObjectName("ProtectionTCCPickup")
        self._pickup.setValidator(QDoubleValidator(0.000001, 1000000000.0, 6, self))
        pickup_value = settings.get("pickup")
        self._pickup.setText("" if pickup_value is None else str(pickup_value))
        self._pickup.setPlaceholderText("Enter pickup current in amperes")
        self._pickup.setAccessibleName("TCC pickup current")
        self._pickup.setAccessibleDescription("Positive pickup current in the configured function's declared current basis, in amperes.")
        self._standard = QComboBox(self)
        self._standard.setObjectName("ProtectionTCCCurveStandard")
        self._standard.setAccessibleName("TCC curve standard")
        self._standard.setAccessibleDescription("Select IEC 60255 or IEEE C37.112 inverse-time characteristic equations.")
        self._standard.addItem("IEC 60255", "IEC")
        self._standard.addItem("IEEE C37.112", "IEEE")
        current_standard = str(settings.get("curve_standard", "IEC")).strip().upper()
        standard_index = self._standard.findData(current_standard)
        self._standard.setCurrentIndex(max(0, standard_index))
        self._curve = QComboBox(self)
        self._curve.setObjectName("ProtectionTCCCurveFamily")
        self._curve.setAccessibleName("TCC inverse-time curve family")
        self._curve.setAccessibleDescription("Select the inverse-time curve family for the chosen standard.")
        self._time_dial = QLineEdit(self)
        self._time_dial.setObjectName("ProtectionTCCTimeDial")
        self._time_dial.setValidator(QDoubleValidator(0.000001, 1000000.0, 6, self))
        iec_dial = settings.get("TMS")
        ieee_dial = settings.get("time_dial")
        if current_standard == "IEC" and iec_dial is None:
            iec_dial = ieee_dial
        elif current_standard == "IEEE" and ieee_dial is None:
            ieee_dial = iec_dial
        self._dial_values = {"IEC": iec_dial, "IEEE": ieee_dial}
        self._active_standard = current_standard
        current_dial = self._dial_values.get(current_standard)
        self._time_dial.setText("" if current_dial is None else str(current_dial))
        self._time_dial.setPlaceholderText("Enter TMS or IEEE time dial")
        self._time_dial.setAccessibleName("TMS or IEEE time dial")
        self._time_dial.setAccessibleDescription(
            "IEC time multiplier setting (TMS) or IEEE time dial (TD), according to the selected standard."
        )
        self._form.addRow("Pickup current", self._pickup)
        self._form.addRow("Curve standard", self._standard)
        self._form.addRow("Curve family", self._curve)
        self._form.addRow("TMS / time dial", self._time_dial)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            tokens.space_md_px, tokens.space_md_px,
            tokens.space_md_px, tokens.space_md_px,
        )
        layout.setSpacing(tokens.space_sm_px)
        layout.addLayout(self._form)
        layout.addWidget(self._status)
        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        self._buttons.button(QDialogButtonBox.StandardButton.Save).setAccessibleName("Save TCC settings")
        self._buttons.button(QDialogButtonBox.StandardButton.Cancel).setAccessibleName("Cancel TCC settings")
        self._buttons.button(QDialogButtonBox.StandardButton.Save).setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._buttons.button(QDialogButtonBox.StandardButton.Cancel).setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._buttons.accepted.connect(self._commit)
        self._buttons.rejected.connect(self.reject)
        layout.addWidget(self._buttons)
        self._standard.currentIndexChanged.connect(self._standard_changed)
        self._rebuild_curve_choices()
        current_curve = str(settings.get("curve", "SI" if current_standard == "IEC" else "MODERATELY_INVERSE")).strip().upper()
        curve_index = self._curve.findData(current_curve)
        if curve_index >= 0:
            self._curve.setCurrentIndex(curve_index)

    def _standard_changed(self, *_: Any) -> None:
        previous = self._active_standard
        self._dial_values[previous] = self._time_dial.text().strip() or None
        current = str(self._standard.currentData() or "IEC")
        self._active_standard = current
        value = self._dial_values.get(current)
        self._time_dial.setText("" if value is None else str(value))
        self._rebuild_curve_choices()

    def _rebuild_curve_choices(self, *_: Any) -> None:
        standard = str(self._standard.currentData() or "IEC")
        previous = self._curve.currentData()
        self._curve.clear()
        for value, label in self._CURVES[standard]:
            self._curve.addItem(label, value)
        index = self._curve.findData(previous)
        if index >= 0:
            self._curve.setCurrentIndex(index)

    def _commit(self) -> None:
        standard = str(self._standard.currentData() or "").strip().upper()
        curve = self._curve.currentData()
        if standard not in self._CURVES or curve is None:
            self._status.setText("Select a supported curve standard and curve family.")
            return
        try:
            pickup = float(self._pickup.text().strip())
            dial = float(self._time_dial.text().strip())
        except (TypeError, ValueError, OverflowError):
            self._status.setText("Enter numeric pickup and time-dial values before saving.")
            return
        if not isfinite(pickup) or pickup <= 0.0 or not isfinite(dial) or dial <= 0.0:
            self._status.setText("Pickup and time-dial values must be finite and greater than zero.")
            return
        self._dial_values[standard] = dial
        settings = {
            "pickup": pickup,
            "curve_standard": standard,
            "curve": str(curve),
        }
        if self._dial_values.get("IEC") is not None:
            settings["TMS"] = self._dial_values["IEC"]
        if self._dial_values.get("IEEE") is not None:
            settings["time_dial"] = self._dial_values["IEEE"]
        try:
            result = self._application.update_protection_function_settings(
                element_id=str(self._configuration.element_id),
                settings=settings,
            )
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError, OverflowError) as exc:
            self._status.setText(f"TCC settings were not saved: {type(exc).__name__}: {exc}")
            return
        if not getattr(result, "success", False):
            self._status.setText(
                "TCC settings were not saved: "
                + str(getattr(result, "message", "Application rejected the update."))
            )
            return
        self.accept()


__all__ = ["ProtectionTCCSettingsDialog"]
