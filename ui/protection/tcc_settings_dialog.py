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
        current_standard = str(self._standard.currentData() or "IEC")
        # Keep the two standards' independent dial settings while the engineer
        # switches the editor between IEC TMS and IEEE time dial.
        self._dial_values = {
            "IEC": settings.get("TMS", settings.get("time_dial")),
            "IEEE": settings.get("time_dial", settings.get("TMS")),
        }
        self._current_standard = current_standard
        self._curve_values = {
            "IEC": "SI",
            "IEEE": "MODERATELY_INVERSE",
        }
        self._curve = QComboBox(self)
        self._curve.setObjectName("ProtectionTCCCurveFamily")
        self._curve.setAccessibleName("TCC inverse-time curve family")
        self._curve.setAccessibleDescription("Select the inverse-time curve family for the chosen standard.")
        self._time_dial = QLineEdit(self)
        self._time_dial.setObjectName("ProtectionTCCTimeDial")
        self._time_dial.setValidator(QDoubleValidator(0.000001, 1000000.0, 6, self))
        current_dial = self._dial_values[current_standard]
        self._time_dial.setText("" if current_dial is None else str(current_dial))
        self._time_dial.setPlaceholderText("Enter the selected standard's dial value")
        self._time_dial.setAccessibleName("IEC TMS" if current_standard == "IEC" else "IEEE time dial")
        self._time_dial.setAccessibleDescription(
            "Independent IEC time multiplier setting (TMS)." if current_standard == "IEC"
            else "Independent IEEE time dial (TD)."
        )
        self._dial_label = QLabel("IEC TMS" if current_standard == "IEC" else "IEEE time dial", self)
        self._form.addRow("Pickup current", self._pickup)
        self._form.addRow("Curve standard", self._standard)
        self._form.addRow("Curve family", self._curve)
        self._form.addRow(self._dial_label, self._time_dial)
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
        self._standard.currentIndexChanged.connect(self._rebuild_curve_choices)
        current_curve = str(
            settings.get("curve", self._curve_values[current_standard])
        ).strip().upper()
        if current_curve in {value for value, _label in self._CURVES[current_standard]}:
            self._curve_values[current_standard] = current_curve
        self._rebuild_curve_choices()

    def _standard_changed(self, *_: Any) -> None:
        """Retain the outgoing standard's dial and restore the incoming one."""
        next_standard = str(self._standard.currentData() or "IEC").strip().upper()
        if next_standard == self._current_standard:
            return
        self._dial_values[self._current_standard] = self._time_dial.text().strip() or None
        self._curve_values[self._current_standard] = self._curve.currentData()
        self._current_standard = next_standard
        value = self._dial_values.get(next_standard)
        self._time_dial.setText("" if value is None else str(value))
        label = "IEC TMS" if next_standard == "IEC" else "IEEE time dial"
        self._dial_label.setText(label)
        self._time_dial.setAccessibleName(label)
        self._time_dial.setAccessibleDescription(
            "Independent IEC time multiplier setting (TMS)." if next_standard == "IEC"
            else "Independent IEEE time dial (TD)."
        )

    def _rebuild_curve_choices(self, *_: Any) -> None:
        standard = str(self._standard.currentData() or "IEC")
        self._curve.clear()
        for value, label in self._CURVES[standard]:
            self._curve.addItem(label, value)
        selected = self._curve_values.get(standard)
        index = self._curve.findData(selected)
        self._curve.setCurrentIndex(max(0, index))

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
        self._dial_values[standard] = self._time_dial.text().strip()
        settings = {
            "pickup": pickup,
            "curve_standard": standard,
            "curve": str(curve),
        }
        # Persist the IEC and IEEE dial independently. A legacy configuration
        # may contain only one alias; retain that value as a fallback until the
        # engineer explicitly supplies the other standard's dial.
        for dial_standard, setting_key in (("IEC", "TMS"), ("IEEE", "time_dial")):
            raw_value = self._dial_values.get(dial_standard)
            if raw_value is None or not str(raw_value).strip():
                continue
            try:
                value = float(raw_value)
            except (TypeError, ValueError, OverflowError):
                if dial_standard == standard:
                    self._status.setText(f"Enter a numeric {setting_key} value before saving.")
                    return
                continue
            if not isfinite(value) or value <= 0.0:
                if dial_standard == standard:
                    self._status.setText(f"{setting_key} must be finite and greater than zero.")
                    return
                continue
            settings[setting_key] = value
        if ("TMS" if standard == "IEC" else "time_dial") not in settings:
            self._status.setText("Enter a valid dial value for the selected curve standard.")
            return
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
