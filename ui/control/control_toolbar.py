"""Professional Control engineering toolbar.

Author: Subhendu Mishra
"""
from __future__ import annotations

from typing import Any, Callable

from ui.core.qt import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


class ControlToolbar(QWidget):
    """Contextual Control actions backed by the canonical Application history."""

    def __init__(
        self,
        *,
        application: Any,
        on_add_rung: Callable[[], None],
        on_remove_rung: Callable[[], None],
        on_remove_component: Callable[[], None],
        on_remove_connection: Callable[[], None],
        on_toggle_rung: Callable[[], None],
        on_move_rung_up: Callable[[], None],
        on_move_rung_down: Callable[[], None],
        on_cancel_tool: Callable[[], None],
        on_execute_cycle: Callable[[], None],
        on_undo_project: Callable[[], None],
        on_redo_project: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("ControlToolbar")
        self._application = application
        self._project_active = False
        self._editing_widgets: list[QPushButton] = []
        self._history_widgets: dict[str, QPushButton] = {}

        root = QHBoxLayout(self)
        root.setContentsMargins(4, 2, 4, 2)
        root.setSpacing(8)
        groups = (
            ("History", (
                ("Undo", on_undo_project, "Undo the latest project-scoped Application command."),
                ("Redo", on_redo_project, "Redo the latest project-scoped Application command."),
            )),
            ("Rung", (
                ("Add Rung", on_add_rung, "Create a new ladder rung."),
                ("Remove Rung", on_remove_rung, "Remove the selected ladder rung."),
                ("Remove Component", on_remove_component, "Remove the selected Ladder component."),
                ("Remove Connection", on_remove_connection, "Disconnect the selected Control signal connection."),
                ("Move Up", on_move_rung_up, "Move the selected rung upward."),
                ("Move Down", on_move_rung_down, "Move the selected rung downward."),
                ("Enable / Disable", on_toggle_rung, "Toggle the selected rung state."),
            )),
            ("Tool", (
                ("Cancel", on_cancel_tool, "Cancel only transient Control tool state."),
            )),
            ("Study", (
                ("Execute Cycle", on_execute_cycle, "Execute the current Control study cycle."),
            )),
        )
        for title, actions in groups:
            group = QVBoxLayout()
            label = QLabel(title, self)
            label.setObjectName("ControlToolbarGroup")
            group.addWidget(label)
            for text, callback, tooltip in actions:
                button = QPushButton(text, self)
                button.setObjectName("ControlToolbarAction")
                button.setToolTip(tooltip)
                button.clicked.connect(
                    lambda _checked=False, callback=callback: callback()
                )
                group.addWidget(button)
                self._editing_widgets.append(button)
                if title == "History":
                    self._history_widgets[text] = button
            root.addLayout(group)
        root.addStretch(1)
        self.refresh_history_state()

    def set_editing_enabled(self, enabled: bool) -> None:
        """Gate every persistent/project action when no Control project is active."""
        self._project_active = bool(enabled)
        for widget in self._editing_widgets:
            widget.setEnabled(self._project_active)
        self.refresh_history_state()

    def refresh_history_state(self) -> None:
        """Mirror project-scoped Application history availability in the toolbar."""
        if not self._project_active:
            can_undo = False
            can_redo = False
        else:
            try:
                can_undo = bool(self._application.can_undo_project())
            except Exception:
                can_undo = False
            try:
                can_redo = bool(self._application.can_redo_project())
            except Exception:
                can_redo = False
        self._history_widgets["Undo"].setEnabled(can_undo)
        self._history_widgets["Redo"].setEnabled(can_redo)


__all__ = ["ControlToolbar"]
