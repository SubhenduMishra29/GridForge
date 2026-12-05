"""Explicit recovery surface for a required editor dependency that is not composed."""
from __future__ import annotations

from ui.core.qt import QLabel, QPushButton, QVBoxLayout, QWidget, Signal


class UnavailableRegionWidget(QWidget):
    """Visible, actionable fallback; never masquerades as a functional panel."""

    recovery_requested = Signal(str)

    def __init__(
        self,
        region_id: str,
        title: str,
        reason: str,
        *,
        recovery_hint: str = "Retry workspace composition after the missing provider is available.",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        for name, value in (("region_id", region_id), ("title", title), ("reason", reason)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string.")
        self.region_id = region_id
        self.reason = reason.strip()
        self.setObjectName(f"UnavailableRegion_{region_id}")
        self.setProperty("gridforge.region_state", "unavailable")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"{title} — unavailable", self))
        detail = QLabel(self.reason, self)
        detail.setWordWrap(True)
        layout.addWidget(detail)
        recovery = QLabel(recovery_hint, self)
        recovery.setWordWrap(True)
        layout.addWidget(recovery)
        retry = QPushButton("Retry workspace composition", self)
        retry.setObjectName(f"RetryRegion_{region_id}")
        retry.clicked.connect(lambda _checked=False: self.recovery_requested.emit(self.region_id))
        layout.addWidget(retry)
        layout.addStretch(1)


__all__ = ["UnavailableRegionWidget"]
