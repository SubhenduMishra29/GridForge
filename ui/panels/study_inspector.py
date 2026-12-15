# ============================================================
# File: ui/panels/study_inspector.py
# GridForge V2 — Contextual Study Inspector
# ============================================================

"""Read-only contextual presentation for the selected Application Study Case."""

from __future__ import annotations

from ui.core.qt import QLabel, QVBoxLayout, QWidget


class StudyInspectorWidget(QWidget):
    """Present selected immutable Study Case data without owning lifecycle state."""

    def __init__(self, *, dashboard: QWidget | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("GridForgeStudyInspector")
        self._identity = QLabel("Select a Study Case in Explorer.", self)
        self._identity.setWordWrap(True)
        self._status = QLabel("Lifecycle: —", self)
        self._freshness = QLabel("Revision freshness: —", self)
        self._configuration = QLabel("Configuration: —", self)
        self._configuration.setWordWrap(True)
        self._provenance = QLabel("Source revision: —", self)
        self._diagnostics = QLabel("Execution / solver diagnostics: —", self)
        self._diagnostics.setWordWrap(True)

        layout = QVBoxLayout(self)
        for widget in (
            self._identity,
            self._status,
            self._freshness,
            self._configuration,
            self._provenance,
            self._diagnostics,
        ):
            layout.addWidget(widget)

        self._dashboard = dashboard
        if dashboard is not None:
            dashboard.setParent(self)
            layout.addWidget(dashboard)
            dashboard.hide()
        layout.addStretch(1)

    def set_study_case(self, row: object | None) -> None:
        """Refresh from an Application read-model row; never mutate the selected case."""
        if row is None:
            self._identity.setText("No Study Case selected.")
            self._status.setText("Lifecycle: —")
            self._freshness.setText("Revision freshness: —")
            self._configuration.setText("Configuration: —")
            self._provenance.setText("Source revision: —")
            self._diagnostics.setText("Execution / solver diagnostics: No selected case.")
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
        diagnostics = ([f"Lifecycle detail: {message}"] if message else []) + list(execution)
        self._diagnostics.setText(
            "Execution / solver diagnostics:\\n" + ("\\n".join(diagnostics) if diagnostics else "No execution diagnostics are published.")
        )
        if self._dashboard is not None:
            self._dashboard.setVisible(study_type == "transient_stability")


__all__ = ["StudyInspectorWidget"]
