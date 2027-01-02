"""Typed Application commands for physical temperature sensor identities."""
from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from ..command import Command

CREATE_RTD = "model.create_rtd"
UPDATE_RTD = "model.update_rtd"
CREATE_THERMOCOUPLE = "model.create_thermocouple"
UPDATE_THERMOCOUPLE = "model.update_thermocouple"
DELETE_RTD = "model.delete_rtd"
DELETE_THERMOCOUPLE = "model.delete_thermocouple"


def _build(command_type: str, payload: dict[str, Any], *, command_id=None,
           correlation_id=None, causation_id=None) -> dict[str, Any]:
    return {"command_type": command_type, "payload": payload,
            "command_id": command_id or uuid4(), "correlation_id": correlation_id,
            "causation_id": causation_id}


class CreateRTDCommand(Command):
    def __init__(self, *, rtd_id: str, name: str = "", wiring_configuration: str = "3_WIRE",
                 in_service: bool = True, equipment_incarnation_id: str | None | object = ...,
                 command_id: UUID | None = None, correlation_id: UUID | None = None,
                 causation_id: UUID | None = None) -> None:
        super().__init__(**_build(CREATE_RTD, {
            "rtd_id": rtd_id, "name": name, "wiring_configuration": wiring_configuration,
            "in_service": in_service, "equipment_incarnation_id": equipment_incarnation_id,
        }, command_id=command_id, correlation_id=correlation_id, causation_id=causation_id))


class UpdateRTDCommand(Command):
    def __init__(self, *, rtd_id: str, name: str | None = None, in_service: bool | None = None,
                 command_id: UUID | None = None, correlation_id: UUID | None = None,
                 causation_id: UUID | None = None) -> None:
        if name is None and in_service is None:
            raise ValueError("UpdateRTDCommand requires at least one mutable field.")
        super().__init__(**_build(UPDATE_RTD, {"rtd_id": rtd_id, "name": name,
            "in_service": in_service}, command_id=command_id,
            correlation_id=correlation_id, causation_id=causation_id))


class CreateThermocoupleCommand(Command):
    def __init__(self, *, thermocouple_id: str, name: str = "", thermocouple_type: str = "K",
                 in_service: bool = True, equipment_incarnation_id: str | None | object = ...,
                 command_id: UUID | None = None, correlation_id: UUID | None = None,
                 causation_id: UUID | None = None) -> None:
        super().__init__(**_build(CREATE_THERMOCOUPLE, {
            "thermocouple_id": thermocouple_id, "name": name,
            "thermocouple_type": thermocouple_type, "in_service": in_service,
            "equipment_incarnation_id": equipment_incarnation_id,
        }, command_id=command_id, correlation_id=correlation_id, causation_id=causation_id))


class UpdateThermocoupleCommand(Command):
    def __init__(self, *, thermocouple_id: str, name: str | None = None,
                 in_service: bool | None = None, command_id: UUID | None = None,
                 correlation_id: UUID | None = None, causation_id: UUID | None = None) -> None:
        if name is None and in_service is None:
            raise ValueError("UpdateThermocoupleCommand requires at least one mutable field.")
        super().__init__(**_build(UPDATE_THERMOCOUPLE, {
            "thermocouple_id": thermocouple_id, "name": name, "in_service": in_service,
        }, command_id=command_id, correlation_id=correlation_id, causation_id=causation_id))


class DeleteRTDCommand(Command):
    def __init__(self, *, rtd_id: str, command_id: UUID | None = None,
                 correlation_id: UUID | None = None, causation_id: UUID | None = None) -> None:
        if not isinstance(rtd_id, str) or not rtd_id.strip():
            raise ValueError("rtd_id must be a non-empty canonical identity.")
        super().__init__(**_build(DELETE_RTD, {"rtd_id": rtd_id.strip()},
            command_id=command_id, correlation_id=correlation_id, causation_id=causation_id))


class DeleteThermocoupleCommand(Command):
    def __init__(self, *, thermocouple_id: str, command_id: UUID | None = None,
                 correlation_id: UUID | None = None, causation_id: UUID | None = None) -> None:
        if not isinstance(thermocouple_id, str) or not thermocouple_id.strip():
            raise ValueError("thermocouple_id must be a non-empty canonical identity.")
        super().__init__(**_build(DELETE_THERMOCOUPLE, {"thermocouple_id": thermocouple_id.strip()},
            command_id=command_id, correlation_id=correlation_id, causation_id=causation_id))


__all__ = ["CREATE_RTD", "UPDATE_RTD", "DELETE_RTD", "CREATE_THERMOCOUPLE", "UPDATE_THERMOCOUPLE",
           "DELETE_THERMOCOUPLE", "CreateRTDCommand", "UpdateRTDCommand", "DeleteRTDCommand",
           "CreateThermocoupleCommand", "UpdateThermocoupleCommand", "DeleteThermocoupleCommand"]
