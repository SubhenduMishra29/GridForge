"""Projection-only QGraphics items for Logic Control / Ladder.

Author: Subhendu Mishra

These items render Application read-model identity/state only. They do not
instantiate Core logic objects, evaluate logic, or mutate Application/Core.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional

from ui.core.qt import QFont, QPainter, QPen, QRectF
from .base_item import BaseItem
from ui.styling.presentation_style import VisualState, visual_pen, visual_brush, visual_font


class ControlPortDirection(str, Enum):
    INPUT = "INPUT"
    OUTPUT = "OUTPUT"


@dataclass(frozen=True, slots=True)
class ControlPortPresentation:
    component_id: str
    port_name: str
    direction: ControlPortDirection
    signal_type: str
    scene_position: tuple[float, float]


class ControlLogicItem(BaseItem):
    """Generic presentation item for one Control read-model component."""

    WIDTH = 90.0
    HEIGHT = 46.0

    def __init__(self, object_id: str, component_type: str, *, state: bool = False, parent=None) -> None:
        super().__init__(object_id, parent)
        self._component_type = str(component_type)
        self._state = bool(state)
        self._inputs: tuple[tuple[str, str], ...] = ()
        self._outputs: tuple[tuple[str, str], ...] = ()
        self._visual_state = VisualState.NORMAL
        self.setAcceptHoverEvents(True)

    def set_ports(self, *, inputs: tuple[tuple[str, str], ...], outputs: tuple[tuple[str, str], ...]) -> None:
        self._inputs = tuple(inputs)
        self._outputs = tuple(outputs)
        self.update()

    @staticmethod
    def _port_local_y(index: int, count: int) -> float:
        if count <= 0:
            return ControlLogicItem.HEIGHT / 2.0
        return ControlLogicItem.HEIGHT * (index + 1) / (count + 1)

    def port_presentations(self) -> tuple[ControlPortPresentation, ...]:
        scene = self.scenePos()
        result: list[ControlPortPresentation] = []
        for index, (name, signal_type) in enumerate(self._inputs):
            result.append(ControlPortPresentation(
                component_id=str(self.object_id), port_name=name,
                direction=ControlPortDirection.INPUT, signal_type=signal_type,
                scene_position=(float(scene.x()), float(scene.y() + self._port_local_y(index, len(self._inputs)))),
            ))
        for index, (name, signal_type) in enumerate(self._outputs):
            result.append(ControlPortPresentation(
                component_id=str(self.object_id), port_name=name,
                direction=ControlPortDirection.OUTPUT, signal_type=signal_type,
                scene_position=(float(scene.x() + self.WIDTH), float(scene.y() + self._port_local_y(index, len(self._outputs)))),
            ))
        return tuple(result)

    @property
    def component_type(self) -> str:
        return self._component_type

    @property
    def state(self) -> bool:
        return self._state

    def update_read_model(self, *, component_type: str | None = None, state: bool | None = None) -> None:
        if component_type is not None:
            self._component_type = str(component_type)
        if state is not None:
            self._state = bool(state)
        self.update()

    def boundingRect(self) -> QRectF:
        return QRectF(0.0, 0.0, self.WIDTH, self.HEIGHT)

    def paint(self, painter: QPainter, option: Any, widget: Optional[Any] = None) -> None:
        """Draw a discipline-specific symbol from the projected component type.

        The item remains a passive projection: geometry and energized state are
        read from the Application snapshot; no logic is evaluated here.
        """
        del option, widget
        interaction_state = (
            VisualState.SELECTED if self.isSelected()
            else VisualState.HOVER if self.isUnderMouse()
            else self._visual_state
        )
        symbol_state = (
            VisualState.CONNECTED
            if self._state and interaction_state is VisualState.NORMAL
            else interaction_state
        )
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(visual_pen("control", symbol_state, width=1.8))
        painter.setBrush(visual_brush("control", symbol_state))
        painter.setFont(visual_font("engineering"))

        kind = self._component_type.lower()
        center_y = self.HEIGHT / 2.0
        if kind in {"normally_open_contact", "normally_closed_contact"}:
            # IEC-style ladder contact: conductor, paired contact blades and
            # the diagonal mark that distinguishes a normally-closed contact.
            painter.drawLine(0.0, center_y, 35.0, center_y)
            painter.drawLine(55.0, center_y, self.WIDTH, center_y)
            painter.drawLine(38.0, 8.0, 38.0, self.HEIGHT - 8.0)
            painter.drawLine(52.0, 8.0, 52.0, self.HEIGHT - 8.0)
            if kind == "normally_closed_contact":
                painter.drawLine(34.0, self.HEIGHT - 5.0, 56.0, 5.0)
        elif kind in {"coil", "set_coil", "reset_coil"}:
            # Ladder output coil with short conductor stubs and two curved
            # sides. Set/reset variants retain the same coil grammar.
            painter.drawLine(0.0, center_y, 27.0, center_y)
            painter.drawLine(63.0, center_y, self.WIDTH, center_y)
            painter.drawArc(QRectF(22.0, 6.0, 24.0, self.HEIGHT - 12.0), -90 * 16, 180 * 16)
            painter.drawArc(QRectF(44.0, 6.0, 24.0, self.HEIGHT - 12.0), 90 * 16, 180 * 16)
            if kind != "coil":
                painter.drawText(QRectF(34.0, 13.0, 22.0, 20.0), 0x84, "S" if kind == "set_coil" else "R")
        else:
            # Function blocks use a bounded block symbol with a compact
            # engineering mnemonic; the type-specific outline distinguishes
            # inversion and the common Boolean gate families.
            block = QRectF(19.0, 5.0, 52.0, self.HEIGHT - 10.0)
            if kind == "not_gate":
                painter.drawLine(27.0, 9.0, 27.0, self.HEIGHT - 9.0)
                painter.drawLine(27.0, 9.0, 62.0, center_y)
                painter.drawLine(62.0, center_y, 27.0, self.HEIGHT - 9.0)
                painter.drawEllipse(QRectF(62.0, center_y - 3.5, 7.0, 7.0))
            elif kind in {"or_gate", "xor_gate"}:
                painter.drawRoundedRect(block, 16.0, 16.0)
                if kind == "xor_gate":
                    painter.drawArc(QRectF(13.0, 5.0, 18.0, self.HEIGHT - 10.0), -90 * 16, 180 * 16)
                painter.drawText(block, 0x84, "OR" if kind == "or_gate" else "XOR")
            else:
                painter.drawRoundedRect(block, 3.0, 3.0)
                mnemonic = {
                    "and_gate": "AND",
                    "timer": "TON",
                    "ton_timer": "TON",
                    "tof_timer": "TOF",
                    "tp_timer": "TP",
                    "latch": "SR",
                    "sr_latch": "SR",
                    "rs_latch": "RS",
                    "interlock": "ILK",
                    "undervoltage_comparator": "UV",
                }.get(kind, kind.replace("_", " ").upper()[:6])
                painter.drawText(block, 0x84, mnemonic)

        # Port markers remain anchored to the exact projected port positions.
        painter.setBrush(visual_brush("control", symbol_state))
        for index, _port in enumerate(self._inputs):
            y = self._port_local_y(index, len(self._inputs))
            painter.drawEllipse(QRectF(-3.0, y - 3.0, 6.0, 6.0))
        for index, _port in enumerate(self._outputs):
            y = self._port_local_y(index, len(self._outputs))
            painter.drawEllipse(QRectF(self.WIDTH - 3.0, y - 3.0, 6.0, 6.0))

    def set_visual_state(self, state: VisualState | str) -> None:
        self._visual_state = state if isinstance(state, VisualState) else VisualState(str(state).lower())
        self.update()

    def hoverEnterEvent(self, event: Any) -> None:
        self._visual_state = VisualState.HOVER
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event: Any) -> None:
        self._visual_state = VisualState.NORMAL
        self.update()
        super().hoverLeaveEvent(event)


class NOContactItem(ControlLogicItem):
    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, "normally_open_contact", **kwargs)


class NCContactItem(ControlLogicItem):
    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, "normally_closed_contact", **kwargs)


class ANDGateItem(ControlLogicItem):
    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, "and_gate", **kwargs)


class ORGateItem(ControlLogicItem):
    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, "or_gate", **kwargs)


class NOTGateItem(ControlLogicItem):
    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, "not_gate", **kwargs)


class XORGateItem(ControlLogicItem):
    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, "xor_gate", **kwargs)


class CoilItem(ControlLogicItem):
    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, "coil", **kwargs)


class SetCoilItem(ControlLogicItem):
    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, "set_coil", **kwargs)


class ResetCoilItem(ControlLogicItem):
    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, "reset_coil", **kwargs)


class TimerItem(ControlLogicItem):
    def __init__(self, object_id: str, *, component_type: str = "timer", **kwargs):
        super().__init__(object_id, component_type, **kwargs)


class LatchItem(ControlLogicItem):
    def __init__(self, object_id: str, *, component_type: str = "latch", **kwargs):
        super().__init__(object_id, component_type, **kwargs)


class InterlockItem(ControlLogicItem):
    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, "interlock", **kwargs)


class UndervoltageComparatorItem(ControlLogicItem):
    """Dedicated projection identifying voltage pickup comparison semantics."""

    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, "undervoltage_comparator", **kwargs)


__all__ = [
    "ControlLogicItem", "NOContactItem", "NCContactItem", "ANDGateItem", "ORGateItem",
    "NOTGateItem", "XORGateItem", "CoilItem", "SetCoilItem", "ResetCoilItem",
    "TimerItem", "LatchItem", "InterlockItem", "UndervoltageComparatorItem", "ControlPortDirection", "ControlPortPresentation",
]
