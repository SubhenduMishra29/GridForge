from __future__ import annotations

from typing import Any
from uuid import uuid4

from core.application.commands.protection_configuration_commands import (
    CreateProtectionZoneCommand,
)
from core.protection.project_configuration import ProtectionZoneConfiguration
from ui.core.qt import (
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    Qt,
)


class ProtectionZonePanel(QGroupBox):
    """Author project-scoped Protection zones through the canonical Application command path."""

    def __init__(self, *, application: Any, parent: Any | None = None) -> None:
        super().__init__("Protection Zones", parent)
        if application is None or not callable(getattr(application, "execute", None)):
            raise TypeError("ProtectionZonePanel requires Application.execute().")
        self._application = application
        self._scope: tuple[str, int] | None = None

        self._target_type = QLineEdit(self)
        self._target_type.setObjectName("ProtectionZoneTargetType")
        self._target_type.setPlaceholderText("Canonical Core type, e.g. bus or branch")
        self._target_id = QLineEdit(self)
        self._target_id.setObjectName("ProtectionZoneTargetIdentity")
        self._target_id.setPlaceholderText("Exact Core object identity")
        self._relay_ids = QLineEdit(self)
        self._relay_ids.setObjectName("ProtectionZoneRelayMembership")
        self._relay_ids.setPlaceholderText("Comma-separated canonical relay IDs")
        self._element_ids = QLineEdit(self)
        self._element_ids.setObjectName("ProtectionZoneElementMembership")
        self._element_ids.setPlaceholderText("Comma-separated configured Protection element IDs")
        self._binding_ids = QLineEdit(self)
        self._binding_ids.setObjectName("ProtectionZoneMeasurementMembership")
        self._binding_ids.setPlaceholderText("Optional comma-separated measurement binding IDs")
        self._trip_target_ids = QLineEdit(self)
        self._trip_target_ids.setObjectName("ProtectionZoneTripTargets")
        self._trip_target_ids.setPlaceholderText("Optional comma-separated trip target IDs")

        form = QFormLayout()
        form.addRow("Protected object type", self._target_type)
        form.addRow("Protected object ID", self._target_id)
        form.addRow("Relay IDs", self._relay_ids)
        form.addRow("Protection element IDs", self._element_ids)
        form.addRow("Measurement binding IDs", self._binding_ids)
        form.addRow("Trip target IDs", self._trip_target_ids)

        self._create = QPushButton("Create uncommissioned zone", self)
        self._create.setObjectName("CreateProtectionZone")
        self._create.setAccessibleName("Create Protection zone")
        self._create.setAccessibleDescription(
            "Create a disabled, uncommissioned project-scoped Protection zone "
            "using explicit Core object, relay, element and measurement identities."
        )
        self._create.clicked.connect(self._create_zone)

        self._table = QTableWidget(0, 7, self)
        self._table.setObjectName("ProtectionZoneInventory")
        self._table.setHorizontalHeaderLabels(
            ("Zone", "Protected object", "Relays", "Elements", "Bindings", "Trip targets", "State")
        )
        self._table.setAccessibleName("Protection zone inventory")
        self._table.setAccessibleDescription(
            "Read-only list of project-scoped Protection zones and their explicit memberships."
        )
        self._table.setWordWrap(True)

        self._status = QLabel(
            "Zone authoring is disabled until an active project is available.", self
        )
        self._status.setObjectName("ProtectionZoneStatus")
        self._status.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._create)
        layout.addWidget(self._table, 1)
        layout.addWidget(self._status)
        self.refresh()

    def _active_scope(self) -> tuple[str, int] | None:
        try:
            lifecycle = self._application.project_lifecycle
            context = lifecycle.context
            generation = lifecycle.activation_generation
            if (
                lifecycle.state != "ACTIVE"
                or not lifecycle.has_project
                or context is None
                or not isinstance(context.project_id, str)
                or not context.project_id.strip()
                or isinstance(generation, bool)
                or not isinstance(generation, int)
                or generation < 1
            ):
                return None
            return context.project_id.strip(), generation
        except (AttributeError, RuntimeError, TypeError, ValueError):
            return None

    @staticmethod
    def _identities(value: str, *, required: bool, field_name: str) -> tuple[str, ...]:
        if not isinstance(value, str):
            raise TypeError(f"{field_name} must be text.")
        values = tuple(part.strip() for part in value.split(",") if part.strip())
        if required and not values:
            raise ValueError(f"{field_name} requires at least one explicit identity.")
        if len(values) != len(set(values)):
            raise ValueError(f"{field_name} cannot contain duplicate identities.")
        return values

    def refresh(self) -> None:
        """Refresh only from the current project's immutable Application zone snapshot."""
        scope = self._active_scope()
        self._scope = scope
        self._table.setRowCount(0)
        self._create.setEnabled(scope is not None)
        if scope is None:
            self._status.setText("No active project; Protection zone authoring is unavailable.")
            return
        try:
            zones = self._application.read_protection_zones()
        except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
            self._status.setText(f"Protection zones could not be read: {exc}")
            self._create.setEnabled(False)
            return
        if self._active_scope() != scope:
            self._scope = None
            self._create.setEnabled(False)
            self._status.setText("Project activation changed while zones were loading; refresh required.")
            return
        if any(getattr(zone, "project_id", None) != scope[0] for zone in zones):
            self._scope = None
            self._create.setEnabled(False)
            self._status.setText("A Protection zone belongs to a different project; inventory withheld.")
            return
        for zone in zones:
            row = self._table.rowCount()
            self._table.insertRow(row)
            state = "ENABLED" if zone.enabled else "COMMISSIONED" if zone.commissioned else "UNCOMMISSIONED"
            values = (
                zone.zone_id,
                f"{zone.protected_object_type}:{zone.protected_object_id}",
                ", ".join(zone.relay_ids),
                ", ".join(zone.protection_element_ids),
                ", ".join(zone.measurement_binding_ids),
                ", ".join(zone.trip_target_ids),
                state,
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, zone.zone_id)
                self._table.setItem(row, column, item)
        self._status.setText(
            f"Project {scope[0]} · activation {scope[1]} · "
            f"{len(zones)} configured Protection zone(s). New zones are created disabled and uncommissioned."
        )

    def _create_zone(self) -> None:
        scope = self._scope
        if scope is None or self._active_scope() != scope:
            self._create.setEnabled(False)
            self._status.setText("Project activation is stale; refresh before creating a Protection zone.")
            return
        try:
            target_type = self._target_type.text().strip().lower()
            target_id = self._target_id.text().strip()
            if not target_type or not target_id:
                raise ValueError("Protected object type and exact Core object ID are required.")
            relay_ids = self._identities(self._relay_ids.text(), required=True, field_name="Relay IDs")
            element_ids = self._identities(
                self._element_ids.text(), required=True, field_name="Protection element IDs"
            )
            binding_ids = self._identities(
                self._binding_ids.text(), required=False, field_name="Measurement binding IDs"
            )
            trip_target_ids = self._identities(
                self._trip_target_ids.text(), required=False, field_name="Trip target IDs"
            )
            revision = self._application.revision
            topology_revision = revision.topology_revision
            zone = ProtectionZoneConfiguration(
                zone_id=str(uuid4()),
                project_id=scope[0],
                protected_object_type=target_type,
                protected_object_id=target_id,
                relay_ids=relay_ids,
                protection_element_ids=element_ids,
                measurement_binding_ids=binding_ids,
                topology_revision=topology_revision,
                trip_target_ids=trip_target_ids,
                enabled=False,
                commissioned=False,
            )
            if self._active_scope() != scope:
                raise RuntimeError("Project activation changed before the zone command was submitted.")
            result = self._application.execute(CreateProtectionZoneCommand(zone=zone))
            if not getattr(result, "success", False):
                message = getattr(result, "message", None) or "Application rejected the Protection zone command."
                self._status.setText(str(message))
                return
            self._status.setText(
                f"Created uncommissioned Protection zone {zone.zone_id}. "
                "The zone remains disabled pending explicit commissioning."
            )
            self.refresh()
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            self._status.setText(f"Protection zone was not created: {exc}")
