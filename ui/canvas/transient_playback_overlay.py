# ============================================================
# GridForge V2 — Read-only transient playback SLD overlay
# ============================================================
"""Project exact transient result samples onto matching SLD equipment items.

This overlay is presentation-only. It never writes Core state, dispatches
control/protection commands, or invents branch current, breaker state, or
thermal values that are absent from the recorded result channels.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from core.application.transient_playback import TransientPlaybackFrame
from ui.core.qt import QGraphicsTextItem, Qt


class TransientSLDPlaybackOverlay:
    """Render typed equipment-associated playback values as disposable SLD labels."""

    _EVENT_TARGET_KINDS = frozenset(
        {"equipment", "breaker", "switch", "disconnector", "fuse"}
    )
    _MAX_LABEL_LINES = 6

    def __init__(
        self,
        *,
        scene: Any,
        selection_manager: Any,
        frame_is_current: Callable[[TransientPlaybackFrame], bool],
    ) -> None:
        if scene is None or not callable(getattr(scene, "removeItem", None)):
            raise TypeError("scene must provide removeItem().")
        if selection_manager is None or not callable(
            getattr(selection_manager, "get_items_for_ids", None)
        ):
            raise TypeError("selection_manager must provide get_items_for_ids().")
        if not callable(frame_is_current):
            raise TypeError("frame_is_current must be callable.")
        self._scene = scene
        self._selection_manager = selection_manager
        self._frame_is_current = frame_is_current
        self._labels: dict[str, QGraphicsTextItem] = {}

    @property
    def active_label_count(self) -> int:
        return len(self._labels)

    def clear(self) -> None:
        """Remove all transient labels without touching their equipment parents."""
        labels, self._labels = tuple(self._labels.values()), {}
        for label in labels:
            try:
                label.setParentItem(None)
                if label.scene() is self._scene:
                    self._scene.removeItem(label)
            except (RuntimeError, ReferenceError):
                # The owning equipment item may already have been removed by
                # a document re-projection; its Qt child is already disposed.
                continue

    def _unique_target(self, identity: str) -> Any | None:
        matches = self._selection_manager.get_items_for_ids(
            (identity,), scene=self._scene
        )
        return matches[0] if len(matches) == 1 else None

    @staticmethod
    def _event_label(event: Any) -> tuple[str, str] | None:
        transition = getattr(event, "transition", None)
        if not isinstance(transition, Mapping):
            return None
        target_id = transition.get("target_id")
        target_kind = str(transition.get("target_kind") or "").strip().lower()
        transition_type = transition.get("transition_type")
        if (
            not isinstance(target_id, str)
            or not target_id.strip()
            or target_kind not in TransientSLDPlaybackOverlay._EVENT_TARGET_KINDS
            or not isinstance(transition_type, str)
            or not transition_type.strip()
        ):
            return None
        description = getattr(event, "description", None)
        text = str(description).strip() if description else transition_type.strip()
        return target_id.strip(), f"Event: {text}"

    def apply_frame(self, frame: TransientPlaybackFrame | None) -> bool:
        """Show one exact frame only while playing and only in its valid project scope."""
        if (
            frame is None
            or not isinstance(frame, TransientPlaybackFrame)
            or frame.playback_state != "playing"
            or not self._frame_is_current(frame)
        ):
            self.clear()
            return False

        grouped: dict[str, list[str]] = {}
        for signal in frame.signals:
            identity = signal.equipment_id or signal.bus_id or signal.machine_id
            if not identity:
                continue
            grouped.setdefault(identity, []).append(
                f"{signal.label}: {signal.value:.6g} {signal.unit}"
            )

        # events_reached is cumulative. Keep only the latest explicit transition
        # per target so the overlay remains bounded during long simulations.
        latest_events: dict[str, tuple[float, str]] = {}
        for event in frame.events_reached:
            event_label = self._event_label(event)
            if event_label is None:
                continue
            target_id, label = event_label
            marker_time = float(getattr(event, "marker_time", event.scheduled_time))
            previous = latest_events.get(target_id)
            if previous is None or marker_time >= previous[0]:
                latest_events[target_id] = (marker_time, label)
        for target_id, (_time_s, label) in latest_events.items():
            grouped.setdefault(target_id, []).append(label)

        desired: dict[str, tuple[Any, str]] = {}
        for identity, lines in grouped.items():
            target = self._unique_target(identity)
            if target is None:
                continue
            desired[identity] = (
                target,
                "\\n".join(lines[: self._MAX_LABEL_LINES]),
            )

        for identity in tuple(self._labels):
            if identity not in desired:
                label = self._labels.pop(identity)
                try:
                    label.setParentItem(None)
                    if label.scene() is self._scene:
                        self._scene.removeItem(label)
                except (RuntimeError, ReferenceError):
                    continue

        for identity, (target, text) in desired.items():
            label = self._labels.get(identity)
            try:
                same_parent = label is not None and label.parentItem() is target
            except (RuntimeError, ReferenceError):
                same_parent = False
            if label is not None and not same_parent:
                self._labels.pop(identity, None)
                try:
                    label.setParentItem(None)
                    if label.scene() is self._scene:
                        self._scene.removeItem(label)
                except (RuntimeError, ReferenceError):
                    pass
                label = None
            if label is None:
                label = QGraphicsTextItem(text, target)
                label.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                label.setZValue(1000.0)
                label.setOpacity(0.96)
                self._labels[identity] = label
            else:
                try:
                    label.setPlainText(text)
                except (RuntimeError, ReferenceError):
                    self._labels.pop(identity, None)
                    label = QGraphicsTextItem(text, target)
                    label.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                    label.setZValue(1000.0)
                    label.setOpacity(0.96)
                    self._labels[identity] = label
            bounds = target.boundingRect()
            label.setPos(float(bounds.right()) + 4.0, float(bounds.top()))
        return True
