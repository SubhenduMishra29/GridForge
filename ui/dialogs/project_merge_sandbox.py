"""Read-only project merge conflict inspection and explicit source selection."""

from __future__ import annotations

from ui.core.feedback import present_operation_failure

import json
from collections.abc import Callable, Mapping
from typing import Any

from core.application.project_merge import (
    ProjectMergeComparison,
    ProjectMergeConflict,
    ProjectMergePreview,
    ProjectMergeResolutionChoice,
    ProjectMergeResolutionDecision,
    ProjectMergeResolvedCandidate,
)
from ui.core.qt import (
    QBrush,
    QColor,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


_CONFLICT_BACKGROUND = "#E65100"
_CONFLICT_FOREGROUND = "#FFFFFF"


def _plain(value: Any) -> Any:
    """Convert immutable merge values into JSON-displayable structures."""
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    return repr(value)


class ProjectMergeSandboxDialog(QDialog):
    """Inspect a detached merge preview and record explicit per-conflict choices.

    This dialog is presentation-only. It never mutates the active Network,
    SLDDocument, DraftNetwork, or persisted project package. A completed
    decision set can be converted into a detached resolved candidate; the
    caller remains responsible for candidate validation and transactional
    Application activation.
    """

    def __init__(
        self,
        preview: ProjectMergePreview,
        *,
        on_decision: Callable[[ProjectMergeResolutionDecision], None] | None = None,
        on_conflict_selected: Callable[[ProjectMergeConflict], None] | None = None,
        comparison_widget: QWidget | None = None,
        on_apply_merge: Callable[[ProjectMergeResolvedCandidate], Any] | None = None,
        parent: Any = None,
    ) -> None:
        super().__init__(parent)
        if not isinstance(preview, ProjectMergePreview):
            raise TypeError("preview must be a ProjectMergePreview.")
        if on_decision is not None and not callable(on_decision):
            raise TypeError("on_decision must be callable or None.")
        if on_conflict_selected is not None and not callable(on_conflict_selected):
            raise TypeError("on_conflict_selected must be callable or None.")
        if comparison_widget is not None and not isinstance(comparison_widget, QWidget):
            raise TypeError("comparison_widget must be a QWidget or None.")
        if on_apply_merge is not None and not callable(on_apply_merge):
            raise TypeError("on_apply_merge must be callable or None.")
        self._preview = preview
        self._on_decision = on_decision
        self._on_conflict_selected = on_conflict_selected
        self._comparison_widget = comparison_widget
        self._on_apply_merge = on_apply_merge
        self._decisions: dict[str, ProjectMergeResolutionDecision] = {}
        self.setObjectName("ProjectMergeSandboxDialog")
        self.setWindowTitle("Project Merge — Conflict Sandbox")
        self.setAccessibleName("Project merge conflict sandbox")
        self.setAccessibleDescription("Review detached three-way merge conflicts and explicitly select the baseline or incoming value for each conflict. Generic blending is disabled; validate the resolved candidate before transactional activation.")
        self.setMinimumSize(760, 520)

        root = QVBoxLayout(self)
        self._summary = QLabel(self)
        self._summary.setObjectName("ProjectMergeSummary")
        self._summary.setAccessibleName("Project merge summary")
        self._summary.setAccessibleDescription("Shows project identity, independent changes and unresolved conflict count.")
        root.addWidget(self._summary)
        if comparison_widget is not None:
            comparison_widget.setParent(self)
            root.addWidget(comparison_widget, 2)

        body = QHBoxLayout()
        self._conflict_list = QListWidget(self)
        self._conflict_list.setObjectName("ProjectMergeConflictList")
        self._conflict_list.setAccessibleName("Project merge conflicts")
        self._conflict_list.setAccessibleDescription("Select each conflict to inspect ancestor, baseline and incoming values and record an explicit source decision.")
        self._conflict_list.currentRowChanged.connect(self._show_conflict)
        body.addWidget(self._conflict_list, 1)

        self._details = QPlainTextEdit(self)
        self._details.setObjectName("ProjectMergeConflictDetails")
        self._details.setReadOnly(True)
        self._details.setAccessibleName("Selected merge conflict details")
        self._details.setAccessibleDescription("Read-only ancestor, baseline and incoming values for the selected conflict.")
        body.addWidget(self._details, 2)
        root.addLayout(body, 1)

        self._decision_status = QLabel(self)
        self._decision_status.setObjectName("ProjectMergeDecisionStatus")
        self._decision_status.setAccessibleName("Merge decision status")
        self._decision_status.setAccessibleDescription("Reports conflict decision completeness, validation and activation outcomes.")
        self._decision_status.setProperty("role", "status")
        root.addWidget(self._decision_status)

        actions = QHBoxLayout()
        self._baseline_button = QPushButton("Retain Baseline", self)
        self._baseline_button.setObjectName("ProjectMergeRetainBaseline")
        self._baseline_button.setAccessibleName("Retain baseline value for selected conflict")
        self._baseline_button.setAccessibleDescription("Use the baseline revision value for the currently selected conflict.")
        self._baseline_button.clicked.connect(
            lambda _checked=False: self._choose(ProjectMergeResolutionChoice.BASELINE)
        )
        actions.addWidget(self._baseline_button)

        self._incoming_button = QPushButton("Accept Incoming", self)
        self._incoming_button.setObjectName("ProjectMergeAcceptIncoming")
        self._incoming_button.setAccessibleName("Accept incoming value for selected conflict")
        self._incoming_button.setAccessibleDescription("Use the incoming revision value for the currently selected conflict.")
        self._incoming_button.clicked.connect(
            lambda _checked=False: self._choose(ProjectMergeResolutionChoice.INCOMING)
        )
        actions.addWidget(self._incoming_button)

        self._blend_button = QPushButton("Blend Data Values", self)
        self._blend_button.setObjectName("ProjectMergeBlendValues")
        self._blend_button.setAccessibleName("Blend merge values unavailable")
        self._blend_button.setAccessibleDescription("Generic blending is disabled because electrical values require property-specific engineering rules.")
        self._blend_button.setEnabled(False)
        self._blend_button.setToolTip(
            "Generic blending is disabled. Electrical values require property-specific "
            "engineering rules and cannot be averaged safely."
        )
        actions.addWidget(self._blend_button)
        self._apply_button = QPushButton("Validate & Apply Merge", self)
        self._apply_button.setObjectName("ProjectMergeValidateAndApply")
        self._apply_button.setAccessibleName("Validate and apply resolved project merge")
        self._apply_button.setAccessibleDescription("Validate the complete detached merge candidate and activate it through the Application project lifecycle.")
        self._apply_button.setToolTip(
            "Validate the fully resolved detached candidate and activate it through the "
            "Application's transactional project lifecycle."
        )
        self._apply_button.setEnabled(False)
        self._apply_button.setVisible(callable(on_apply_merge))
        self._apply_button.clicked.connect(self._apply_merge)
        actions.addWidget(self._apply_button)
        actions.addStretch(1)

        close_buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Close,
            parent=self,
        )
        close_buttons.setAccessibleName("Project merge sandbox actions")
        close_buttons.setAccessibleDescription("Close the merge sandbox or validate and apply the fully resolved candidate.")
        close_buttons.rejected.connect(self.reject)
        actions.addWidget(close_buttons)
        root.addLayout(actions)
        for button, name, description in (
            (self._baseline_button, "Retain baseline conflict value", "Choose the baseline revision value for the selected conflict."),
            (self._incoming_button, "Accept incoming conflict value", "Choose the incoming revision value for the selected conflict."),
            (self._blend_button, "Generic blend unavailable", "Generic electrical value blending is disabled for engineering safety."),
            (self._apply_button, "Validate and apply project merge", "Validate and transactionally activate the complete resolved candidate."),
        ):
            button.setAccessibleName(name)
            button.setAccessibleDescription(description)
        close_button = close_buttons.button(QDialogButtonBox.StandardButton.Close)
        if close_button is not None:
            close_button.setAccessibleName("Close project merge sandbox")
            close_button.setAccessibleDescription("Close without applying the detached merge candidate.")
        focus_order = (
            self._conflict_list, self._details, self._baseline_button,
            self._incoming_button, self._apply_button, close_button,
        )
        focus_order = tuple(control for control in focus_order if control is not None and control.isVisible())
        for previous, current in zip(focus_order, focus_order[1:]):
            QWidget.setTabOrder(previous, current)

        self._populate_conflicts()

    @property
    def decisions(self) -> tuple[ProjectMergeResolutionDecision, ...]:
        """Return recorded decisions in canonical preview conflict order."""
        return tuple(
            self._decisions[item.path]
            for item in self._preview.conflicts
            if item.path in self._decisions
        )

    @property
    def is_complete(self) -> bool:
        """Whether every preview conflict has one explicit source decision."""
        return len(self._decisions) == len(self._preview.conflicts)

    def resolved_candidate(self) -> ProjectMergeResolvedCandidate:
        """Build a detached resolved candidate; this does not activate or mutate it."""
        if not self.is_complete:
            raise ValueError("Every merge conflict requires an explicit source decision.")
        return ProjectMergeComparison.resolve(self._preview, self.decisions)

    def _populate_conflicts(self) -> None:
        count = len(self._preview.conflicts)
        self._summary.setText(
            f"Project {self._preview.project_id} · "
            f"{len(self._preview.changes)} non-conflicting changes · "
            f"{count} conflicts"
        )
        if not count:
            self._conflict_list.addItem("No conflicts — preview is ready for validation.")
            self._conflict_list.setEnabled(False)
            self._baseline_button.setEnabled(False)
            self._incoming_button.setEnabled(False)
            self._decision_status.setText("No conflict decisions required.")
            self._apply_button.setEnabled(callable(self._on_apply_merge))
            self._details.setPlainText(
                "The detached three-way comparison produced no unresolved conflicts. "
                "Validate the candidate before Application activation."
            )
            return
        for conflict in self._preview.conflicts:
            item = QListWidgetItem(f"●  {conflict.kind.value.upper()}  {conflict.path}")
            item.setBackground(QBrush(QColor(_CONFLICT_BACKGROUND)))
            item.setForeground(QBrush(QColor(_CONFLICT_FOREGROUND)))
            self._conflict_list.addItem(item)
        self._conflict_list.setCurrentRow(0)
        self._update_decision_status()

    def _show_conflict(self, row: int) -> None:
        if row < 0 or row >= len(self._preview.conflicts):
            self._details.clear()
            self._baseline_button.setEnabled(False)
            self._incoming_button.setEnabled(False)
            return
        conflict = self._preview.conflicts[row]
        self._baseline_button.setEnabled(True)
        self._incoming_button.setEnabled(True)
        self._details.setPlainText(self._format_conflict(conflict))
        if callable(self._on_conflict_selected):
            self._on_conflict_selected(conflict)

    @staticmethod
    def _format_conflict(conflict: ProjectMergeConflict) -> str:
        values = {
            "path": conflict.path,
            "classification": conflict.kind.value,
            "ancestor": (
                _plain(conflict.ancestor_value) if conflict.ancestor_exists else "<absent>"
            ),
            "baseline": (
                _plain(conflict.baseline_value) if conflict.baseline_exists else "<absent>"
            ),
            "incoming": (
                _plain(conflict.incoming_value) if conflict.incoming_exists else "<absent>"
            ),
        }
        return json.dumps(values, indent=2, ensure_ascii=False, allow_nan=False)

    def _apply_merge(self) -> None:
        callback = self._on_apply_merge
        if not callable(callback) or not self.is_complete:
            return
        try:
            candidate = self.resolved_candidate()
            callback(candidate)
        except Exception as exc:
            present_operation_failure(self._decision_status, "The resolved merge was not activated. The active project remains unchanged; review the candidate and retry.", exc)
            return
        self._decision_status.setText(
            "Validated merge activated. Save the project to persist the two-parent revision."
        )
        self.accept()

    def _choose(self, choice: ProjectMergeResolutionChoice) -> None:
        row = self._conflict_list.currentRow()
        if row < 0 or row >= len(self._preview.conflicts):
            return
        conflict = self._preview.conflicts[row]
        decision = ProjectMergeResolutionDecision(conflict.path, choice)
        self._decisions[conflict.path] = decision
        item = self._conflict_list.item(row)
        item.setText(
            f"✓  {conflict.kind.value.upper()}  {conflict.path}  [{choice.value.upper()}]"
        )
        if callable(self._on_decision):
            self._on_decision(decision)
        self._update_decision_status()
        self._show_conflict(row)

    def _update_decision_status(self) -> None:
        total = len(self._preview.conflicts)
        selected = len(self._decisions)
        self._decision_status.setText(
            f"Resolved {selected} of {total} conflicts. "
            + ("Candidate can proceed to detached validation." if selected == total else
               "Choose Baseline or Incoming for each remaining conflict.")
        )
        self._apply_button.setEnabled(
            callable(self._on_apply_merge) and selected == total
        )


__all__ = ["ProjectMergeSandboxDialog"]
