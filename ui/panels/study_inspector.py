# ============================================================
# File: ui/panels/study_inspector.py
# GridForge V2 — Contextual Study Inspector
# ============================================================

"""Read-only contextual presentation for the selected Application Study Case."""

from __future__ import annotations

from typing import Any

from ui.core.qt import QLabel, QVBoxLayout, QWidget


class StudyInspectorWidget(QWidget):
    """Present selected Study Case configuration and provenance without owning state."""

    def __init__(self, *, dashboard: QWidget | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("GridForgeStudyInspector")
        self._heading = QLabel("Study Inspector", self)
        self._identity = QLabel("Select a Study Case in Explorer.", self)
        self._identity.setWordWrap(True)
        self._status = QLabel("Lifecycle: —", self)
        self._freshness = QLabel("Revision freshness: —", self)
        self._configuration = QLabel("Configuration: —", self)
        self._configuration.setWordWrap(True)
        self._provenance = QLabel("Source revision: —", self)
        self._diagnostics = QLabel("Diagnostics: —", self)
        self._diagnostics.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.addWidget(self._heading)
        layout.addWidget(self._identity)
        layout.addWidget(self._status)
        layout.addWidget(self._freshness)
        layout.addWidget(self._configuration)
        layout.addWidget(self._provenance)
        layout.addWidget(self._diagnostics)
        self._dashboard = dashboard
        if dashboard is not None:
            dashboard.setParent(self)
            layout.addWidget(dashboard)
            dashboard.hide()
        layout.addStretch(1)

    def set_study_case(self, row: object | None) -> None:
        """Refresh from the immutable StudyCaseRow projection; never mutate a case."""
        if row is None:
            self._identity.setText("No Study Case selected.")
            self._status.setText("Lifecycle: —")
            self._freshness.setText("Revision freshness: —")
            self._configuration.setText("Configuration: —")
            self._provenance.setText("Source revision: —")
            self._diagnostics.setText("Diagnostics: No selected case.")
            if self._dashboard is not None:
                self._dashboard.hide()
            return

        name = str(getattr(row, "display_name", "Study Case"))
        study_type = str(getattr(row, "study_type", "unknown"))
        status = str(getattr(row, "status", "unknown"))
        current = bool(getattr(row, "current", True))
        self._identity.setText(f"{name}\\nType: {study_type}")
        self._status.setText(f"Lifecycle: {status}")
        self._freshness.setText(
            "Revision freshness: CURRENT" if current else "Revision freshness: STALE"
        )

        details = tuple(str(value) for value in (getattr(row, "details", ()) or ()))
        configuration = tuple(value for value in details if value.startswith("configuration"))
        provenance = tuple(value for value in details if value.startswith("case_source_revision"))
        execution = tuple(
            value for value in details
            if not value.startswith("configuration") and not value.startswith("case_source_revision")
        )
        self._configuration.setText(
            "Configuration:\\n" + ("\\n".join(configuration) if configuration else "Not supplied by the Study Case read model.")
        )
        self._provenance.setText(
            "Source revision:\\n" + ("\\n".join(provenance) if provenance else "Unavailable")
        )
        message = str(getattr(row, "message", "") or "").strip()
        diagnostic_lines = []
        if message:
            diagnostic_lines.append(f"Lifecycle detail: {message}")
        diagnostic_lines.extend(execution)
        self._diagnostics.setText(
            "Execution / solver diagnostics:\\n" + ("\\n".join(diagnostic_lines) if diagnostic_lines else "No execution diagnostics are published.")
        )
        if self._dashboard is not None:
            self._dashboard.setVisible(study_type == "transient_stability")


__all__ = ["StudyInspectorWidget"]
