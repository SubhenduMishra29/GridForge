from __future__ import annotations

from uuid import uuid4

import ui.canvas.transient_playback_overlay as overlay_module
from core.application.read_models import TransientEventReadModel
from core.application.revision import ProjectRevision
from core.application.transient_playback import (
    TransientPlaybackFrame,
    TransientPlaybackSignalSample,
)
from ui.canvas.transient_playback_overlay import TransientSLDPlaybackOverlay


class _Rect:
    def right(self):
        return 10.0

    def top(self):
        return -5.0


class _Target:
    def __init__(self, identity, scene):
        self.object_id = identity
        self._scene = scene
        self.children = []

    def boundingRect(self):
        return _Rect()


class _Scene:
    def removeItem(self, item):
        item._scene = None


class _Label:
    def __init__(self, text, parent):
        self.text = text
        self._parent = parent
        self._scene = parent._scene
        self.position = None
        parent.children.append(self)

    def setAcceptedMouseButtons(self, _buttons):
        pass

    def setZValue(self, _value):
        pass

    def setOpacity(self, _value):
        pass

    def setPos(self, x, y):
        self.position = (x, y)

    def setPlainText(self, text):
        self.text = text

    def parentItem(self):
        return self._parent

    def setParentItem(self, parent):
        self._parent = parent

    def scene(self):
        return self._scene


class _Selection:
    def __init__(self, targets):
        self.targets = targets

    def get_items_for_ids(self, identities, scene=None):
        del scene
        return tuple(self.targets[value] for value in identities if value in self.targets)


def _frame(*, state="playing"):
    event = TransientEventReadModel(
        event_id="event-1",
        event_type="switching",
        scheduled_time=0.0,
        dispatch_time=0.0,
        priority=1,
        description="Breaker opened",
        status="succeeded",
        transition={
            "transition_type": "breaker_state",
            "target_kind": "breaker",
            "target_id": "CB-01",
        },
    )
    signal = TransientPlaybackSignalSample(
        signal_id="signal-1",
        label="Terminal voltage",
        quantity="voltage",
        unit="pu",
        value=0.98,
        source_index=0,
        bus_id="BUS-01",
        equipment_id="BUS-01",
    )
    return TransientPlaybackFrame(
        session_id=uuid4(),
        study_id=uuid4(),
        project_id="project-1",
        activation_generation=2,
        source_revision=ProjectRevision(model_revision=4, topology_revision=7),
        record_id=None,
        sample_index=0,
        simulation_time_s=0.0,
        signals=(signal,),
        events_reached=(event,),
        discontinuities_at_sample=(),
        playback_state=state,
    )


def test_overlay_projects_only_exact_equipment_associated_signals_and_events(monkeypatch):
    monkeypatch.setattr(overlay_module, "QGraphicsTextItem", _Label)
    scene = _Scene()
    bus = _Target("BUS-01", scene)
    breaker = _Target("CB-01", scene)
    overlay = TransientSLDPlaybackOverlay(
        scene=scene,
        selection_manager=_Selection({"BUS-01": bus, "CB-01": breaker}),
        frame_is_current=lambda frame: frame.project_id == "project-1",
    )

    assert overlay.apply_frame(_frame()) is True
    assert overlay.active_label_count == 2
    assert bus.children[0].text == "Terminal voltage: 0.98 pu"
    assert breaker.children[0].text == "Event: Breaker opened"


def test_overlay_clears_for_paused_or_stale_frames(monkeypatch):
    monkeypatch.setattr(overlay_module, "QGraphicsTextItem", _Label)
    scene = _Scene()
    bus = _Target("BUS-01", scene)
    overlay = TransientSLDPlaybackOverlay(
        scene=scene,
        selection_manager=_Selection({"BUS-01": bus}),
        frame_is_current=lambda frame: frame.activation_generation == 2,
    )

    assert overlay.apply_frame(_frame()) is True
    assert overlay.active_label_count == 1
    assert overlay.apply_frame(_frame(state="paused")) is False
    assert overlay.active_label_count == 0
    assert overlay.apply_frame(_frame()) is True
    stale = _frame()
    object.__setattr__(stale, "activation_generation", 1)
    assert overlay.apply_frame(stale) is False
    assert overlay.active_label_count == 0


def test_overlay_does_not_guess_target_when_identity_is_ambiguous(monkeypatch):
    monkeypatch.setattr(overlay_module, "QGraphicsTextItem", _Label)
    scene = _Scene()
    first = _Target("BUS-01", scene)
    second = _Target("BUS-01", scene)

    class AmbiguousSelection:
        def get_items_for_ids(self, identities, scene=None):
            del identities, scene
            return (first, second)

    overlay = TransientSLDPlaybackOverlay(
        scene=scene,
        selection_manager=AmbiguousSelection(),
        frame_is_current=lambda _frame: True,
    )
    assert overlay.apply_frame(_frame()) is True
    assert overlay.active_label_count == 0
