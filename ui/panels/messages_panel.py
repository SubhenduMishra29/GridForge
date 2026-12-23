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
        self._validation_targets: dict[
            int, tuple[Any, str, str | None, str | None, int | None]
        ] = {}
        self._events: tuple[str, ...] = ()
        self._targeted_diagnostics: tuple[tuple[str, Any, str], ...] = ()
        self._selection_manager: Any | None = None
        self._diagnostic_locator: Callable[[Any, str], bool] | None = None
        self._diagnostic_document_activator: Callable[[str, str, int], bool] | None = None
        self._diagnostic_router: Any | None = None
        self._routed_diagnostic_handlers: dict[str, Callable[[dict[str, Any]], Any]] = {}
        self._routed_diagnostics: dict[str, tuple[dict[str, Any], ...]] = {}

        self._list = QListWidget(self)
        self._list.setObjectName("MessagesEventsList")
        self._list.setAccessibleName("Messages and diagnostics")
        self._list.setAccessibleDescription(
            "Application events and engineering diagnostics. Activate an SLD, Control or Protection diagnostic "
            "to open its owning workspace and focus the exact current object in the originating project activation."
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
        resolved: dict[
            int, tuple[Any, str, str | None, str | None, int | None]
        ] = {}
        for target in targets:
            if not isinstance(target, tuple) or len(target) not in {3, 4, 6}:
                raise ValueError(
                    "validation targets must contain index, identity, domain, and "
                    "optional document ID plus project ID and activation generation."
                )
            index, identity, domain = target[:3]
            document_id = target[3] if len(target) >= 4 else None
            project_id = target[4] if len(target) == 6 else None
            activation_generation = target[5] if len(target) == 6 else None
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(self._validation):
                raise ValueError("validation target index must identify an existing message row.")
            if identity is None or not isinstance(domain, str) or not domain.strip():
                raise ValueError("validation target identity and domain are required.")
            if document_id is not None and (not isinstance(document_id, str) or not document_id.strip()):
                raise ValueError("validation target document ID must be non-empty when supplied.")
            if len(target) == 6 and (
                not isinstance(project_id, str)
                or not project_id.strip()
                or isinstance(activation_generation, bool)
                or not isinstance(activation_generation, int)
                or activation_generation < 1
            ):
                raise ValueError("document navigation provenance must include project ID and positive activation generation.")
            resolved[index] = (
                identity,
                domain.strip(),
                document_id.strip() if isinstance(document_id, str) else None,
                project_id.strip() if isinstance(project_id, str) else None,
                activation_generation if isinstance(activation_generation, int) else None,
            )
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
        document_activator: Callable[[str, str, int], bool] | None = None,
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

    def bind_diagnostic_navigation_router(self, router: Any) -> None:
        if router is None or not callable(getattr(router, "navigate", None)):
            raise TypeError("diagnostic router must provide navigate().")
        self._diagnostic_router = router

    def bind_routed_diagnostic_handler(self, workspace_id: str, handler: Callable[[dict[str, Any]], Any]) -> None:
        if workspace_id not in {"control", "protection"} or not callable(handler):
            raise ValueError("routed diagnostic handler must target Control or Protection.")
        self._routed_diagnostic_handlers[workspace_id] = handler

    def set_routed_diagnostics(self, source: str, entries: Iterable[dict[str, Any]]) -> None:
        if not isinstance(source, str) or not source.strip():
            raise ValueError("diagnostic source must be non-empty.")
        normalized = []
        for entry in entries:
            if not isinstance(entry, dict):
                raise TypeError("routed diagnostic entries must be dictionaries.")
            workspace_id = entry.get("workspace_id")
            project_id = entry.get("project_id")
            generation = entry.get("activation_generation")
            if (
                workspace_id not in {"control", "protection"}
                or not isinstance(project_id, str) or not project_id.strip()
                or isinstance(generation, bool) or not isinstance(generation, int) or generation < 1
            ):
                continue
            normalized.append(dict(entry))
        self._routed_diagnostics[source.strip()] = tuple(normalized)
        self._render()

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
        if isinstance(target, dict):
            workspace_id = target.get("workspace_id")
            handler = self._routed_diagnostic_handlers.get(workspace_id)
            router = self._diagnostic_router
            if router is None or handler is None:
                self.append_message("No shared diagnostic handler is registered for this workspace.")
                return
            success, message = router.navigate(
                workspace_id,
                target.get("project_id"),
                target.get("activation_generation"),
                lambda: handler(target),
            )
            if not success:
                self.append_message(message)
            return
        if not isinstance(target, tuple) or len(target) != 5:
            self._navigate_sld_diagnostic(item)
            return
        _identity, _domain, _document_id, project_id, generation = target
        router = self._diagnostic_router
        if router is None:
            self._navigate_sld_diagnostic(item)
            return
        success, message = router.navigate(
            "sld",
            project_id,
            generation,
            lambda: self._navigate_sld_diagnostic(item),
        )
        if not success:
            self.append_message(message)

    def _navigate_sld_diagnostic(self, item: QListWidgetItem) -> bool:
        target = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(target, tuple) or len(target) != 5:
            self.append_message(
                "Diagnostic target has no complete document/project provenance; navigation was rejected."
            )
            return False
        identity, domain, document_id, project_id, activation_generation = target
        manager = self._selection_manager
        locator = self._diagnostic_locator
        if manager is None or locator is None:
            return False
        # Messages diagnostics must identify one exact originating document
        # and project activation. Never resolve a legacy/unqualified identity
        # against whichever SLD document happens to be active now.
        activate_document = self._diagnostic_document_activator
        if (
            not isinstance(document_id, str)
            or not document_id.strip()
            or not isinstance(project_id, str)
            or not project_id.strip()
            or isinstance(activation_generation, bool)
            or not isinstance(activation_generation, int)
            or activation_generation < 1
            or activate_document is None
            or activate_document(document_id, project_id, activation_generation) is not True
        ):
            self.append_message(
                "Diagnostic document is stale, unavailable, or belongs to another project activation."
            )
            return False
        resolved = locator(identity, domain)
        if resolved is False or resolved is None:
            self.append_message(
                "Diagnostic target is no longer visible in the active SLD document."
            )
            return False
        if isinstance(resolved, tuple):
            if len(resolved) != 2 or resolved[0] is None or not isinstance(resolved[1], str) or not resolved[1].strip():
                self.append_message("Diagnostic target could not be resolved to a selectable SLD object.")
                return False
            selection_identity, selection_domain = resolved
        else:
            selection_identity, selection_domain = identity, domain

        # Messages/validation diagnostics are SLD navigation surfaces. Never
        # allow a stale or malformed locator result to write into Control,
        # Protection, or an arbitrary SelectionManager domain.
        allowed_domains = {
            str(getattr(manager, "NODE", "node")),
            str(getattr(manager, "CONNECTION", "connection")),
            str(getattr(manager, "TERMINAL", "terminal")),
        }
        if not isinstance(selection_domain, str) or selection_domain not in allowed_domains:
            self.append_message(
                "Diagnostic target resolved outside the SLD selection domains; navigation was rejected."
            )
            return False
        manager.select_single(selection_identity, domain=selection_domain)
        return True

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
                identity, domain, document_id, project_id, activation_generation = target
                if document_id is not None:
                    item_target = (
                        identity,
                        domain,
                        document_id,
                        project_id,
                        activation_generation,
                    )
                else:
                    item_target = (identity, domain)
                item.setData(Qt.ItemDataRole.UserRole, item_target)
                item.setToolTip(
                    "Open the originating SLD document and focus the affected object."
                    if len(item_target) == 5
                    else "Visible diagnostic only: complete document/project provenance is unavailable."
                )
            self._list.addItem(item)
        for message in self._events:
            item = QListWidgetItem(message)
            item.setData(Qt.ItemDataRole.UserRole + 1, self._severity_for_message(message))
            item.setData(Qt.ItemDataRole.UserRole + 2, "event")
            self._list.addItem(item)
        for source, entries in self._routed_diagnostics.items():
            for target in entries:
                item = QListWidgetItem(str(target.get("message", "Engineering diagnostic")))
                item.setData(Qt.ItemDataRole.UserRole, target)
                item.setData(Qt.ItemDataRole.UserRole + 1, self._severity_for_message(item.text()))
                item.setData(Qt.ItemDataRole.UserRole + 2, str(source) + ":" + str(target.get("workspace_id")))
                item.setToolTip("Activate to navigate to the exact workspace diagnostic target in its originating project activation.")
                self._list.addItem(item)
        for message, identity, domain in self._targeted_diagnostics:
            item = QListWidgetItem(message)
            item.setData(Qt.ItemDataRole.UserRole, (identity, domain))
            item.setData(Qt.ItemDataRole.UserRole + 1, "UNSPECIFIED")
            item.setData(Qt.ItemDataRole.UserRole + 2, "targeted_diagnostic")
            item.setToolTip(
                "Visible diagnostic only: this legacy targeted diagnostic has no document/project provenance."
            )
            self._list.addItem(item)


__all__ = ["MessagesPanelWidget"]
