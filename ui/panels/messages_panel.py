# ============================================================
# GridForge V2 — Messages / Events Panel
# Author: Subhendu Mishra
# ============================================================
from __future__ import annotations

from typing import Any, Callable, Iterable

from ui.core.qt import QLabel, QListWidget, QListWidgetItem, QVBoxLayout, QWidget, Qt


class MessagesPanelWidget(QWidget):
    """Presentation surface combining Application events and actionable diagnostics."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("GridForgePanel_messages")
        self._validation: tuple[str, ...] = ()
        self._validation_targets: dict[int, tuple[Any, str, str | None]] = {}
        self._events: tuple[str, ...] = ()
        self._targeted_diagnostics: tuple[tuple[str, Any, str], ...] = ()
        self._selection_manager: Any | None = None
        self._diagnostic_locator: Callable[[Any, str], bool] | None = None
        self._diagnostic_document_activator: Callable[[str], bool] | None = None

        self._list = QListWidget(self)
        self._list.setObjectName("MessagesEventsList")
        self._list.setAccessibleName("Messages and diagnostics")
        self._list.setAccessibleDescription(
            "Application events and validation diagnostics. Activate a navigable diagnostic "
            "to open its source SLD document and focus the affected object."
        )
        self._list.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._list.itemClicked.connect(self._navigate_diagnostic)
        self._list.itemActivated.connect(self._navigate_diagnostic)
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        title = QLabel("Messages / Events", self)
        title.setProperty("role", "panelTitle")
        root.addWidget(title)
        root.addWidget(self._list)

    def set_messages(self, messages: Iterable[str]) -> None:
        self.set_validation_messages(messages)

    def set_validation_messages(
        self,
        messages: Iterable[str],
        targets: Iterable[tuple[Any, ...]] = (),
    ) -> None:
        """Replace validation rows and attach canonical navigation targets by row index."""
        self._validation = tuple(str(message) for message in messages)
        resolved: dict[int, tuple[Any, str, str | None]] = {}
        for target in targets:
            if not isinstance(target, tuple) or len(target) not in {3, 4}:
                raise ValueError("validation targets must contain index, identity, domain and optional document ID.")
            index, identity, domain = target[:3]
            document_id = target[3] if len(target) == 4 else None
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(self._validation):
                raise ValueError("validation target index must identify an existing message row.")
            if identity is None or not isinstance(domain, str) or not domain.strip():
                raise ValueError("validation target identity and domain are required.")
            if document_id is not None and (not isinstance(document_id, str) or not document_id.strip()):
                raise ValueError("validation target document ID must be non-empty when supplied.")
            resolved[index] = (identity, domain.strip(), document_id.strip() if isinstance(document_id, str) else None)
        self._validation_targets = resolved
        self._render()

    def set_event_messages(self, messages: Iterable[str]) -> None:
        self._events = tuple(str(message) for message in messages)
        self._render()

    def bind_diagnostic_navigation(
        self,
        selection_manager: Any,
        locator: Callable[[Any, str], bool],
        *,
        document_activator: Callable[[str], bool] | None = None,
    ) -> None:
        if selection_manager is None or not callable(getattr(selection_manager, "select_single", None)):
            raise TypeError("selection_manager must provide select_single().")
        if not callable(locator):
            raise TypeError("diagnostic locator must be callable.")
        if document_activator is not None and not callable(document_activator):
            raise TypeError("document_activator must be callable or None.")
        self._selection_manager = selection_manager
        self._diagnostic_locator = locator
        self._diagnostic_document_activator = document_activator

    def append_message(self, message: str) -> None:
        self._events = (*self._events, str(message))
        self._render()

    def clear_targeted_diagnostics(self) -> None:
        """Discard navigation targets owned by the outgoing project/document."""
        if not self._targeted_diagnostics:
            return
        self._targeted_diagnostics = ()
        self._render()

    def append_targeted_diagnostic(self, message: str, identity: Any, domain: str) -> None:
        if not isinstance(message, str) or not message.strip():
            raise ValueError("diagnostic message must be non-empty.")
        if identity is None or not isinstance(domain, str) or not domain.strip():
            raise ValueError("diagnostic target identity and domain are required.")
        self._targeted_diagnostics = (
            *self._targeted_diagnostics,
            (message.strip(), identity, domain.strip()),
        )
        self._render()

    def _navigate_diagnostic(self, item: QListWidgetItem) -> None:
        target = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(target, tuple) or len(target) not in {2, 3}:
            return
        identity, domain = target[:2]
        document_id = target[2] if len(target) == 3 else None
        manager = self._selection_manager
        locator = self._diagnostic_locator
        if manager is None or locator is None:
            return
        # Activate the originating document through the canonical workspace
        # adapter before resolving its SLD identity. Never resolve a background
        # document's identity against the currently visible scene.
        if document_id is not None:
            activate_document = self._diagnostic_document_activator
            if activate_document is None or activate_document(document_id) is not True:
                self.append_message(
                    "Diagnostic document is no longer available or could not be activated."
                )
                return
        resolved = locator(identity, domain)
        if resolved is False or resolved is None:
            self.append_message(
                "Diagnostic target is no longer visible in the active SLD document."
            )
            return
        if isinstance(resolved, tuple):
            if len(resolved) != 2 or resolved[0] is None or not isinstance(resolved[1], str) or not resolved[1].strip():
                self.append_message("Diagnostic target could not be resolved to a selectable SLD object.")
                return
            selection_identity, selection_domain = resolved
        else:
            selection_identity, selection_domain = identity, domain
        manager.select_single(selection_identity, domain=selection_domain)

    @staticmethod
    def _severity_for_message(message: str) -> str:
        """Expose normalized severity as item data for filtering/accessibility clients."""
        text = str(message).lstrip()
        candidate = text.split(None, 1)[0].upper() if text else ""
        if candidate in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            return candidate
        parts = text.split(" | ", 2)
        if len(parts) == 3 and parts[1].strip().upper() in {
            "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"
        }:
            return parts[1].strip().upper()
        return "INFO"

    def _render(self) -> None:
        self._list.clear()
        for index, message in enumerate(self._validation):
            item = QListWidgetItem(message)
            item.setData(Qt.ItemDataRole.UserRole + 1, self._severity_for_message(message))
            item.setData(Qt.ItemDataRole.UserRole + 2, "validation")
            target = self._validation_targets.get(index)
            if target is not None:
                identity, domain, document_id = target
                item.setData(
                    Qt.ItemDataRole.UserRole,
                    (identity, domain, document_id) if document_id is not None else (identity, domain),
                )
                item.setToolTip("Open the originating SLD document and focus the affected object.")
            self._list.addItem(item)
        for message in self._events:
            item = QListWidgetItem(message)
            item.setData(Qt.ItemDataRole.UserRole + 1, self._severity_for_message(message))
            item.setData(Qt.ItemDataRole.UserRole + 2, "event")
            self._list.addItem(item)
        for message, identity, domain in self._targeted_diagnostics:
            item = QListWidgetItem(message)
            item.setData(Qt.ItemDataRole.UserRole, (identity, domain))
            item.setData(Qt.ItemDataRole.UserRole + 1, "UNSPECIFIED")
            item.setData(Qt.ItemDataRole.UserRole + 2, "targeted_diagnostic")
            item.setToolTip("Select and focus the affected SLD object.")
            self._list.addItem(item)


__all__ = ["MessagesPanelWidget"]
