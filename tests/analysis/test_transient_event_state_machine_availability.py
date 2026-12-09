from __future__ import annotations

from types import SimpleNamespace

from core.analysis.transient_event_state import TransientEventState


def _state(*, breaker_closed: bool, switch_available: bool) -> TransientEventState:
    snapshot = SimpleNamespace(
        machine_connection_paths={"G-1": ("CB-1",)},
        switch_available_states={"CB-1": switch_available},
    )
    return TransientEventState(
        snapshot=snapshot,
        breaker_states={"CB-1": breaker_closed},
        equipment_states={},
        active_fault=None,
        topology_revision=7,
    )


def test_machine_connection_requires_closed_and_available_switch():
    assert _state(breaker_closed=True, switch_available=True).is_machine_connected("G-1")
    assert not _state(breaker_closed=True, switch_available=False).is_machine_connected("G-1")
    assert not _state(breaker_closed=False, switch_available=True).is_machine_connected("G-1")
