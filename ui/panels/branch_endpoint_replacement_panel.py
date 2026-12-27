# ============================================================
# GridForge V2 — Line / Cable Endpoint Replacement Panel
# ============================================================

"""Engineer-facing, fail-closed paired endpoint replacement workflow."""

from __future__ import annotations

from typing import Any
from collections.abc import Mapping

from ui.core.qt import QComboBox, QFormLayout, QGroupBox, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget
from ui.projection.projection_state import ProjectionState
from core.model import EndpointReference, EquipmentType
from core.application.commands.connection_commands import ReplaceBranchEndpointsCommand


class BranchEndpointReplacementPanel(QWidget):
    """Select canonical Bus attachments and preview a paired branch replacement."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("BranchEndpointReplacementPanel")
        self._application: Any | None = None
        self._target: ProjectionState | None = None
        self._candidates: tuple[EndpointReference, ...] = ()
        self._awaiting_projection_refresh = False
        self._status = QLabel("Select a committed Line or Cable to replace its endpoints.", self)
        self._status.setWordWrap(True)
        group = QGroupBox("Line / Cable endpoint replacement", self)
        form = QFormLayout(group)
        self._from_combo = QComboBox(group)
        self._from_combo.setObjectName("BranchReplacementFromEndpoint")
        self._to_combo = QComboBox(group)
        self._to_combo.setObjectName("BranchReplacementToEndpoint")
        form.addRow("New FROM Bus attachment", self._from_combo)
        form.addRow("New TO Bus attachment", self._to_combo)
        self._preview = QLabel("Select both replacement endpoints to preview the proposed change.", group)
        self._preview.setWordWrap(True)
        self._apply = QPushButton("Review and Replace Both Endpoints", self)
        self._apply.setObjectName("ReviewBranchEndpointReplacement")
        self._apply.clicked.connect(self._confirm_replacement)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.addWidget(group)
        layout.addWidget(self._preview)
        layout.addWidget(self._apply)
        layout.addWidget(self._status)
        self._from_combo.currentIndexChanged.connect(self._refresh_preview)
        self._to_combo.currentIndexChanged.connect(self._refresh_preview)
        self.hide()

    def unbind_application(self) -> None:
        """Release the Application reference and clear project-scoped endpoint choices."""
        self._application = None
        self.set_target(None)
        self._candidates = ()
        self._from_combo.clear()
        self._to_combo.clear()
        self._status.setText("Application is not bound.")
        self._apply.setEnabled(False)

    def bind_application(self, application: Any) -> None:
        if application is None or not callable(getattr(application, "read_network", None)) or not callable(getattr(application, "execute", None)):
            raise TypeError("Application must provide read_network() and execute(command).")
        self._application = application
        self._refresh_candidates()

    def set_target(self, target: ProjectionState | None) -> None:
        self._target = target
        self._awaiting_projection_refresh = False
        kind = str(getattr(target, "display_type", "")).strip().lower() if target is not None else ""
        supported = target is not None and target.identity_kind == "element" and kind in {"line", "lines", "cable", "cables"}
        self.setVisible(bool(supported))
        self._apply.setEnabled(bool(supported and self._application is not None))
        if not supported:
            self._from_combo.clear()
            self._to_combo.clear()
            self._preview.setText("Select a committed Line or Cable.")
            return
        self._refresh_candidates()

    @staticmethod
    def _bus_reference(raw: Any) -> EndpointReference | None:
        if not isinstance(raw, Mapping) or raw.get("kind") != "bus":
            return None
        endpoint = raw.get("endpoint", raw)
        if not isinstance(endpoint, Mapping) or endpoint.get("kind") != "bus":
            return None
        bus_id = endpoint.get("object_id")
        attachment_id = endpoint.get("attachment_id")
        if not isinstance(bus_id, str) or not isinstance(attachment_id, str):
            return None
        try:
            return EndpointReference.bus(bus_id=bus_id, attachment_id=attachment_id)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _label(reference: EndpointReference) -> str:
        return f"Bus {reference.object_id} · {reference.attachment_id}"

    @staticmethod
    def _key(reference: EndpointReference) -> tuple[str, str]:
        return reference.object_id, str(reference.attachment_id)

    def _refresh_candidates(self) -> None:
        self._from_combo.clear()
        self._to_combo.clear()
        self._candidates = ()
        if self._application is None or self._target is None:
            self._apply.setEnabled(False)
            return
        try:
            network = self._application.read_network()
        except (RuntimeError, TypeError, ValueError, KeyError) as exc:
            self._status.setText(f"Endpoint candidates unavailable: {exc}")
            self._apply.setEnabled(False)
            return
        candidates: dict[tuple[str, str], EndpointReference] = {}
        for raw in getattr(network, "bus_attachment_candidates", ()):
            reference = self._bus_reference(raw)
            if reference is not None:
                candidates[self._key(reference)] = reference
        self._candidates = tuple(candidates[key] for key in sorted(candidates))
        for reference in self._candidates:
            label = self._label(reference)
            self._from_combo.addItem(label, reference)
            self._to_combo.addItem(label, reference)
        enabled = len(self._candidates) >= 2 and not self._awaiting_projection_refresh
        self._apply.setEnabled(enabled)
        if len(self._candidates) < 2:
            self._status.setText("At least two distinct canonical Bus attachment slots are required. No endpoint identity was inferred.")
        elif self._awaiting_projection_refresh:
            self._status.setText("Replacement was submitted. Refresh or reselect this branch to load the new current endpoints; another replacement is disabled until then.")
        else:
            self._status.setText(f"{len(self._candidates)} canonical Bus attachment slot(s) loaded from the Application Network read model.")
        self._refresh_preview()

    def _refresh_preview(self, *_args: Any) -> None:
        source = self._from_combo.currentData()
        target = self._to_combo.currentData()
        if not isinstance(source, EndpointReference) or not isinstance(target, EndpointReference):
            self._preview.setText("Select both replacement endpoints to preview the proposed change.")
            return
        self._preview.setText(
            "Proposed pair:\n"
            f"FROM → {self._label(source)}\n"
            f"TO → {self._label(target)}\n"
            "Both branch endpoints will be replaced atomically; branch identity and conductor/electrical parameters remain unchanged."
        )
        self._apply.setEnabled(source != target and self._target is not None and self._application is not None and not self._awaiting_projection_refresh)

    def _confirm_replacement(self) -> None:
        target = self._target
        application = self._application
        if self._awaiting_projection_refresh:
            self._status.setText("Replacement was submitted. Refresh the selected branch projection before another endpoint change.")
            return
        if target is None or application is None:
            self._status.setText("Replacement is unavailable: no committed branch or Application runtime is selected.")
            return
        selected_from = self._from_combo.currentData()
        selected_to = self._to_combo.currentData()
        if not isinstance(selected_from, EndpointReference) or not isinstance(selected_to, EndpointReference) or selected_from == selected_to:
            self._status.setText("Choose two distinct canonical Bus attachment references.")
            return
        attributes = dict(target.attributes or {})
        endpoint_projection = attributes.get("branch_endpoint_references") or {}
        for role in ("FROM", "TO"):
            state = endpoint_projection.get(role) or {}
            if state.get("status") != "resolved" or not isinstance(state.get("reference"), Mapping):
                self._status.setText(f"Current {role} endpoint is not uniquely resolved in Simple Wire topology; replacement is blocked.")
                return
        expected_from = attributes.get("from_endpoint") or attributes.get("endpoint_from_id")
        expected_to = attributes.get("to_endpoint") or attributes.get("endpoint_to_id")
        if not expected_from or not expected_to:
            self._status.setText("Current endpoint IDs are missing from the read model; replacement is blocked.")
            return
        kind = str(target.display_type).strip().lower()
        equipment_type = EquipmentType.LINE if kind in {"line", "lines"} else EquipmentType.CABLE
        from_terminal = EndpointReference.terminal(equipment_type=equipment_type, equipment_id=target.object_id, terminal_role="FROM")
        to_terminal = EndpointReference.terminal(equipment_type=equipment_type, equipment_id=target.object_id, terminal_role="TO")
        current_from = endpoint_projection["FROM"]["reference"]
        current_to = endpoint_projection["TO"]["reference"]
        summary = (
            f"Branch: {kind.title()} {target.object_id}\n\n"
            f"Current FROM: Bus {current_from.get('object_id')} · {current_from.get('attachment_id')}\n"
            f"Proposed FROM: {self._label(selected_from)}\n\n"
            f"Current TO: Bus {current_to.get('object_id')} · {current_to.get('attachment_id')}\n"
            f"Proposed TO: {self._label(selected_to)}\n\n"
            "This replaces both endpoint bindings in one Application transaction. "
            "The branch identity and electrical/conductor configuration are preserved."
        )
        answer = QMessageBox.question(
            self,
            "Confirm Line / Cable endpoint replacement",
            summary,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            self._status.setText("Endpoint replacement cancelled; no changes committed.")
            return
        try:
            command = ReplaceBranchEndpointsCommand(
                from_terminal=from_terminal,
                to_terminal=to_terminal,
                expected_from_endpoint_id=str(expected_from),
                expected_to_endpoint_id=str(expected_to),
                target_from=selected_from,
                target_to=selected_to,
            )
            result = application.execute(command)
        except (RuntimeError, TypeError, ValueError, KeyError) as exc:
            self._status.setText(f"Endpoint replacement rejected; no changes committed: {exc}")
            return
        if not bool(getattr(result, "success", False)):
            self._status.setText("Endpoint replacement rejected; no changes committed: " + str(getattr(result, "message", "Application command failed.")))
            return
        self._awaiting_projection_refresh = True
        self._status.setText("Both endpoints replaced successfully through one Application transaction. Refresh or reselect this branch to load the new current endpoints; another replacement is disabled until then.")
        self._refresh_candidates()


__all__ = ["BranchEndpointReplacementPanel"]
