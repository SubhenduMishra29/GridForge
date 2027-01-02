"""Detached transient-study event scheduling helpers."""

from __future__ import annotations

from typing import Any, Iterable

from core.solver.dynamics.events import EventManager, EventOperation, SimulationEvent

from .transient_event_state import TransientEventState


def schedule_breaker_open(
    manager: EventManager,
    state: TransientEventState,
    time: float,
    breaker_id: str,
    *,
    affected_equipment_ids: Iterable[str] = (),
    event_id: str,
    priority: int = 0,
) -> SimulationEvent:
    breaker_id, affected = state.validate_switch_target(breaker_id, affected_equipment_ids)
    return manager.add(
        time,
        lambda: state.set_breaker(breaker_id, False, affected),
        event_id=event_id,
        event_type="breaker_open",
        priority=priority,
        metadata={
            "target_kind": "switch",
            "target_id": str(breaker_id),
            "operation": "open",
            "breaker_id": breaker_id,
            "target_bus_ids": state.snapshot.switch_connections[breaker_id],
            "affected_equipment_ids": affected,
            "machine_ids": state.machines_for_switch(breaker_id),
            "machine_connection_paths": {
                machine_id: state.snapshot.machine_connection_paths[machine_id]
                for machine_id in state.machines_for_switch(breaker_id)
            },
        },
        revision_reader=lambda: state.topology_revision,
        transaction_owner=state,
        operation=EventOperation("switch", str(breaker_id), "open"),
    )


def schedule_breaker_close(
    manager: EventManager,
    state: TransientEventState,
    time: float,
    breaker_id: str,
    *,
    affected_equipment_ids: Iterable[str] = (),
    event_id: str,
    priority: int = 0,
) -> SimulationEvent:
    breaker_id, affected = state.validate_switch_target(breaker_id, affected_equipment_ids)
    return manager.add(
        time,
        lambda: state.set_breaker(breaker_id, True, affected),
        event_id=event_id,
        event_type="breaker_close",
        priority=priority,
        metadata={
            "target_kind": "switch",
            "target_id": str(breaker_id),
            "operation": "close",
            "breaker_id": breaker_id,
            "target_bus_ids": state.snapshot.switch_connections[breaker_id],
            "affected_equipment_ids": affected,
            "machine_ids": state.machines_for_switch(breaker_id),
            "machine_connection_paths": {
                machine_id: state.snapshot.machine_connection_paths[machine_id]
                for machine_id in state.machines_for_switch(breaker_id)
            },
        },
        revision_reader=lambda: state.topology_revision,
        transaction_owner=state,
        operation=EventOperation("switch", str(breaker_id), "close"),
    )


def schedule_equipment_state(manager: EventManager, state: TransientEventState, time: float, equipment_id: str, conducting: bool, *, event_id: str, priority: int = 0) -> SimulationEvent:
    key = state.validate_equipment_target(equipment_id)
    if not isinstance(conducting, bool):
        raise TypeError("Transient equipment conducting state must be an explicit bool.")
    machine_ids = state.machines_for_switch(key)
    return manager.add(
        time,
        lambda: state.set_equipment(key, conducting),
        event_id=event_id,
        event_type="equipment_state",
        priority=priority,
        metadata={
            "target_kind": "equipment",
            "target_id": key,
            "operation": "conducting" if conducting else "nonconducting",
            "equipment_id": key,
            "target_bus_ids": state.snapshot.switch_connections.get(key, ()),
            "conducting": conducting,
            "machine_ids": machine_ids,
            "machine_connection_paths": {
                machine_id: state.snapshot.machine_connection_paths[machine_id]
                for machine_id in machine_ids
            },
        },
        revision_reader=lambda: state.topology_revision,
        transaction_owner=state,
        operation=EventOperation("equipment", key, "conducting" if conducting else "nonconducting"),
    )


def schedule_fault_apply(manager: EventManager, state: TransientEventState, time: float, fault: Any, *, event_id: str, priority: int = 0) -> SimulationEvent:
    return manager.add(
        time,
        lambda: state.apply_fault(fault),
        event_id=event_id,
        event_type="fault_apply",
        priority=priority,
        metadata={
            "target_kind": "fault",
            "target_id": "active_fault",
            "operation": "apply",
            "fault_id": str(getattr(fault, "fault_id", "")) or None,
            "fault_bus_id": str(getattr(fault, "bus_id", "")) or None,
            "fault_type": type(fault).__name__,
        },
        revision_reader=lambda: state.topology_revision,
        transaction_owner=state,
        operation=EventOperation("fault", "active_fault", "apply"),
    )


def schedule_fault_clear(manager: EventManager, state: TransientEventState, time: float, *, event_id: str, priority: int = 0) -> SimulationEvent:
    return manager.add(
        time,
        state.clear_fault,
        event_id=event_id,
        event_type="fault_clear",
        priority=priority,
        metadata={"target_kind": "fault", "target_id": "active_fault", "operation": "clear"},
        revision_reader=lambda: state.topology_revision,
        transaction_owner=state,
        operation=EventOperation("fault", "active_fault", "clear"),
    )


__all__ = [
    "schedule_breaker_open",
    "schedule_breaker_close",
    "schedule_equipment_state",
    "schedule_fault_apply",
    "schedule_fault_clear",
]
