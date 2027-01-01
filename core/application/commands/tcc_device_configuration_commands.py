"""Immutable Application commands for TCC device configuration lifecycle."""
from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from core.protection.tcc_device_configuration import TCCDeviceConfiguration
from ..command import Command

CREATE_TCC_DEVICE_CONFIGURATION = "tcc.create_device_configuration"
UPDATE_TCC_DEVICE_CONFIGURATION = "tcc.update_device_configuration"
COMMISSION_TCC_DEVICE_CONFIGURATION = "tcc.commission_device_configuration"
REVOKE_TCC_DEVICE_CONFIGURATION = "tcc.revoke_device_configuration"


def _base(command_type: str, payload: dict[str, Any], command_id: UUID | None,
          correlation_id: UUID | None, causation_id: UUID | None) -> dict[str, Any]:
    return {
        "command_type": command_type, "payload": payload,
        "command_id": command_id or uuid4(),
        "correlation_id": correlation_id, "causation_id": causation_id,
    }


def _scope(project_id: str, activation_generation: int) -> tuple[str, int]:
    if not isinstance(project_id, str) or not project_id.strip():
        raise ValueError("project_id must be a non-empty string.")
    if isinstance(activation_generation, bool) or not isinstance(activation_generation, int) or activation_generation < 1:
        raise ValueError("activation_generation must be a positive integer.")
    return project_id.strip(), activation_generation


class CreateTCCDeviceConfigurationCommand(Command):
    def __init__(self, *, configuration: TCCDeviceConfiguration, project_id: str,
                 activation_generation: int, command_id: UUID | None = None,
                 correlation_id: UUID | None = None, causation_id: UUID | None = None) -> None:
        if not isinstance(configuration, TCCDeviceConfiguration):
            raise TypeError("configuration must be TCCDeviceConfiguration.")
        project_id, activation_generation = _scope(project_id, activation_generation)
        super().__init__(**_base(CREATE_TCC_DEVICE_CONFIGURATION, {
            "configuration": configuration, "project_id": project_id,
            "activation_generation": activation_generation,
        }, command_id, correlation_id, causation_id))


class UpdateTCCDeviceConfigurationCommand(Command):
    def __init__(self, *, configuration: TCCDeviceConfiguration, expected_revision: int,
                 project_id: str, activation_generation: int, command_id: UUID | None = None,
                 correlation_id: UUID | None = None, causation_id: UUID | None = None) -> None:
        if not isinstance(configuration, TCCDeviceConfiguration):
            raise TypeError("configuration must be TCCDeviceConfiguration.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 1:
            raise ValueError("expected_revision must be a positive integer.")
        project_id, activation_generation = _scope(project_id, activation_generation)
        super().__init__(**_base(UPDATE_TCC_DEVICE_CONFIGURATION, {
            "configuration": configuration, "expected_revision": expected_revision,
            "project_id": project_id, "activation_generation": activation_generation,
        }, command_id, correlation_id, causation_id))


class CommissionTCCDeviceConfigurationCommand(Command):
    def __init__(self, *, configuration_id: str, expected_revision: int,
                 project_id: str, activation_generation: int, command_id: UUID | None = None,
                 correlation_id: UUID | None = None, causation_id: UUID | None = None) -> None:
        if not isinstance(configuration_id, str) or not configuration_id.strip():
            raise ValueError("configuration_id must be a non-empty string.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 1:
            raise ValueError("expected_revision must be a positive integer.")
        project_id, activation_generation = _scope(project_id, activation_generation)
        super().__init__(**_base(COMMISSION_TCC_DEVICE_CONFIGURATION, {
            "configuration_id": configuration_id.strip(), "expected_revision": expected_revision,
            "project_id": project_id, "activation_generation": activation_generation,
        }, command_id, correlation_id, causation_id))


class RevokeTCCDeviceConfigurationCommand(Command):
    def __init__(self, *, configuration_id: str, expected_revision: int, reason: str,
                 project_id: str, activation_generation: int, command_id: UUID | None = None,
                 correlation_id: UUID | None = None, causation_id: UUID | None = None) -> None:
        if not isinstance(configuration_id, str) or not configuration_id.strip():
            raise ValueError("configuration_id must be a non-empty string.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 1:
            raise ValueError("expected_revision must be a positive integer.")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason must be a non-empty string.")
        project_id, activation_generation = _scope(project_id, activation_generation)
        super().__init__(**_base(REVOKE_TCC_DEVICE_CONFIGURATION, {
            "configuration_id": configuration_id.strip(), "expected_revision": expected_revision,
            "reason": reason.strip(), "project_id": project_id,
            "activation_generation": activation_generation,
        }, command_id, correlation_id, causation_id))


__all__ = [
    "CREATE_TCC_DEVICE_CONFIGURATION", "UPDATE_TCC_DEVICE_CONFIGURATION",
    "COMMISSION_TCC_DEVICE_CONFIGURATION", "REVOKE_TCC_DEVICE_CONFIGURATION",
    "CreateTCCDeviceConfigurationCommand", "UpdateTCCDeviceConfigurationCommand",
    "CommissionTCCDeviceConfigurationCommand", "RevokeTCCDeviceConfigurationCommand",
]
