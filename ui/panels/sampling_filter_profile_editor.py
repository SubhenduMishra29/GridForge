"""SLD Inspector editor for engineer-authored sampled-signal profiles."""
from __future__ import annotations

from typing import Any

from core.measurement.sampling_filter import SamplingFilterConfiguration
from ui.core.qt import QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget


class SamplingFilterProfileEditor(QWidget):
    """Authors per-channel filter profiles through the Application manager."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SamplingFilterProfileEditor")
        self._application: Any | None = None
        self._refreshing = False
        self._channels: dict[str, Any] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        group = QGroupBox("Sampling / Anti-alias Filter", self)
        form = QFormLayout(group)
        self._channel = QComboBox(group)
        self._channel.setObjectName("SamplingFilterChannel")
        self._profile_id = QLineEdit(group)
        self._profile_id.setPlaceholderText("Engineer-defined profile identity")
        self._sample_rate = self._number(group, 0.0, 1.0e9, 3)
        self._cutoff = self._number(group, 0.0, 1.0e9, 3)
        self._taps = self._number(group, 3.0, 9999.0, 0)
        self._taps.setSingleStep(2.0)
        self._decimation = self._number(group, 1.0, 4096.0, 0)
        self._cycles = self._number(group, 0.0, 1000.0, 4)
        self._frequency = self._number(group, 0.0, 10000.0, 4)
        for label, widget in (
            ("Measurement channel", self._channel),
            ("Profile ID", self._profile_id),
            ("Input sample rate (Hz)", self._sample_rate),
            ("Low-pass cutoff (Hz)", self._cutoff),
            ("FIR tap count (odd)", self._taps),
            ("Decimation factor", self._decimation),
            ("RMS window (cycles)", self._cycles),
            ("Nominal system frequency (Hz)", self._frequency),
        ):
            form.addRow(label, widget)
        layout.addWidget(group)
        actions = QHBoxLayout()
        self._apply = QPushButton("Apply Profile", self)
        self._apply.setObjectName("SamplingFilterApply")
        self._remove = QPushButton("Remove Profile", self)
        self._remove.setObjectName("SamplingFilterRemove")
        actions.addWidget(self._apply)
        actions.addWidget(self._remove)
        layout.addLayout(actions)
        self._status = QLabel("Bind a project and select a MeasurementChannel.", self)
        self._status.setWordWrap(True)
        self._status.setObjectName("SamplingFilterStatus")
        layout.addWidget(self._status)
        self._channel.currentIndexChanged.connect(self._load_selected)
        self._apply.clicked.connect(self._apply_profile)
        self._remove.clicked.connect(self._remove_profile)
        self._set_enabled(False)

    @staticmethod
    def _number(parent: QWidget, minimum: float, maximum: float, decimals: int) -> QDoubleSpinBox:
        control = QDoubleSpinBox(parent)
        control.setDecimals(decimals)
        control.setRange(minimum, maximum)
        control.setValue(minimum)
        control.setSpecialValueText("Required" if minimum == 0.0 else "")
        return control

    def bind_application(self, application: Any) -> None:
        if application is None or not callable(getattr(application, "upsert_sampling_filter_profile", None)):
            raise TypeError("Application must provide sampling-filter profile authoring.")
        self._application = application
        self.refresh()

    def refresh(self) -> None:
        application = self._application
        if application is None:
            self._set_enabled(False)
            return
        try:
            channels = tuple(application.read_measurement_channel_configurations())
            definitions = {item.channel_id: item for item in channels}
        except (RuntimeError, TypeError, ValueError) as exc:
            self._channels = {}
            self._status.setText(f"Measurement channels unavailable: {exc}")
            self._set_enabled(False)
            return
        self._channels = definitions
        selected = self._channel.currentData()
        self._refreshing = True
        try:
            self._channel.clear()
            for channel in channels:
                self._channel.addItem(
                    f"{channel.channel_id} · {channel.signal_type} · {channel.phase}",
                    channel.channel_id,
                )
            index = self._channel.findData(selected)
            self._channel.setCurrentIndex(index if index >= 0 else (0 if channels else -1))
        finally:
            self._refreshing = False
        self._set_enabled(bool(channels))
        self._load_selected()

    def _set_enabled(self, enabled: bool) -> None:
        for control in (
            self._channel, self._profile_id, self._sample_rate, self._cutoff,
            self._taps, self._decimation, self._cycles, self._frequency,
            self._apply, self._remove,
        ):
            control.setEnabled(enabled)
        if not enabled:
            self._remove.setEnabled(False)

    def _load_selected(self, *_args: Any) -> None:
        if self._refreshing or self._application is None:
            return
        channel_id = self._channel.currentData()
        if not channel_id:
            self._set_enabled(False)
            self._status.setText("No MeasurementChannels are authored in this project.")
            return
        self._set_enabled(True)
        try:
            binding = self._application.sampled_signal_conditioning_service.binding_for_channel(str(channel_id))
        except (AttributeError, KeyError, RuntimeError):
            self._profile_id.clear()
            for control in (self._sample_rate, self._cutoff, self._cycles, self._frequency):
                control.setValue(0.0)
            self._taps.setValue(3.0)
            self._decimation.setValue(1.0)
            self._remove.setEnabled(False)
            self._status.setText("No filter profile is configured. Enter the engineer's acquisition/filter data.")
            return
        profile = binding["profile"]
        self._profile_id.setText(profile.profile_id)
        self._sample_rate.setValue(profile.sampling_frequency_hz)
        self._cutoff.setValue(profile.cutoff_frequency_hz)
        self._taps.setValue(profile.tap_count)
        self._decimation.setValue(profile.decimation_factor)
        self._cycles.setValue(binding["window_cycles"])
        self._frequency.setValue(binding["nominal_frequency_hz"])
        self._remove.setEnabled(True)
        self._status.setText(f"{profile.profile_id} · revision {profile.revision}")

    def _apply_profile(self) -> None:
        channel_id = self._channel.currentData()
        if not channel_id:
            return
        profile_id = self._profile_id.text().strip()
        if not profile_id:
            self._status.setText("Profile ID is required.")
            return
        try:
            profile = SamplingFilterConfiguration(
                profile_id=profile_id,
                sampling_frequency_hz=self._sample_rate.value(),
                cutoff_frequency_hz=self._cutoff.value(),
                tap_count=int(self._taps.value()),
                decimation_factor=int(self._decimation.value()),
                revision=1,
            )
            binding = {
                "channel_id": str(channel_id),
                "profile": {
                    "profile_id": profile.profile_id,
                    "sampling_frequency_hz": profile.sampling_frequency_hz,
                    "cutoff_frequency_hz": profile.cutoff_frequency_hz,
                    "tap_count": profile.tap_count,
                    "decimation_factor": profile.decimation_factor,
                    "revision": profile.revision,
                },
                "window_cycles": self._cycles.value(),
                "nominal_frequency_hz": self._frequency.value(),
            }
            saved = self._application.upsert_sampling_filter_profile(binding)
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            self._status.setText(f"Profile rejected: {exc}")
            return
        self._status.setText(
            f"Applied {saved['profile'].profile_id} revision {saved['profile'].revision}. Save the project to persist it."
        )
        self._load_selected()

    def _remove_profile(self) -> None:
        channel_id = self._channel.currentData()
        if not channel_id:
            return
        try:
            self._application.remove_sampling_filter_profile(str(channel_id))
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            self._status.setText(f"Profile removal rejected: {exc}")
            return
        self._load_selected()
        self._status.setText(f"Removed the sampling/filter profile from {channel_id}.")
