"""Application handlers for transactional TCC device configuration commands."""
from __future__ import annotations

from typing import Callable, Mapping

from .results import ApplicationResult
from .commands.tcc_device_configuration_commands import (
    CREATE_TCC_DEVICE_CONFIGURATION, UPDATE_TCC_DEVICE_CONFIGURATION,
    COMMISSION_TCC_DEVICE_CONFIGURATION, REVOKE_TCC_DEVICE_CONFIGURATION,
)


class TCCDeviceConfigurationCommandHandlers:
    """Bind typed TCC lifecycle commands to the canonical Application service."""

    def __init__(self, service, *, scope_provider: Callable[[], tuple[str, int] | None],
                 authorization_provider=None, provider_registry_provider=None,
                 association_validator=None,
                 workbench_mode_provider: Callable[[], object] | None = None) -> None:
        if service is None or not callable(scope_provider) or not callable(workbench_mode_provider):
            raise ValueError("TCC service, active project scope and workbench mode providers are required.")
        self._service = service
        self._scope_provider = scope_provider
        self._authorization_provider = authorization_provider
        self._provider_registry_provider = provider_registry_provider
        self._association_validator = association_validator
        self._workbench_mode_provider = workbench_mode_provider

    def _require_edit_mode(self) -> None:
        from .workbench_mode import WorkbenchMode

        if self._workbench_mode_provider() is not WorkbenchMode.EDIT:
            raise RuntimeError("TCC configuration lifecycle commands are unavailable in Study Mode.")

    def handlers(self) -> Mapping[str, object]:
        return {
            CREATE_TCC_DEVICE_CONFIGURATION: self.create,
            UPDATE_TCC_DEVICE_CONFIGURATION: self.update,
            COMMISSION_TCC_DEVICE_CONFIGURATION: self.commission,
            REVOKE_TCC_DEVICE_CONFIGURATION: self.revoke,
        }

    def _scope(self, command):
        scope = self._scope_provider()
        expected = (command.payload["project_id"], command.payload["activation_generation"])
        if scope != expected:
            raise RuntimeError("TCC command is fenced from a different or stale project activation.")
        return expected

    @staticmethod
    def _success(value, message: str) -> ApplicationResult:
        return ApplicationResult.success_result(value=value, message=message)

    def create(self, command, context, transaction):
        self._require_edit_mode()
        project_id, generation = self._scope(command)
        value = self._service.create_configuration(
            command.payload["configuration"], project_id=project_id,
            activation_generation=generation, transaction=transaction,
        )
        return self._success(value, "TCC device configuration created as draft.")

    def update(self, command, context, transaction):
        self._require_edit_mode()
        project_id, generation = self._scope(command)
        value = self._service.update_configuration(
            command.payload["configuration"], expected_revision=command.payload["expected_revision"],
            project_id=project_id, activation_generation=generation, transaction=transaction,
        )
        return self._success(value, "TCC device configuration draft updated.")

    def commission(self, command, context, transaction):
        self._require_edit_mode()
        project_id, generation = self._scope(command)
        registry = self._provider_registry_provider() if self._provider_registry_provider else None
        value = self._service.commission_configuration(
            command.payload["configuration_id"], expected_revision=command.payload["expected_revision"],
            project_id=project_id, activation_generation=generation, transaction=transaction,
            authorization_provider=self._authorization_provider, provider_registry=registry,
            association_validator=self._association_validator,
        )
        return self._success(value, "TCC device configuration commissioned with trusted authorization.")

    def revoke(self, command, context, transaction):
        self._require_edit_mode()
        project_id, generation = self._scope(command)
        value = self._service.revoke_configuration(
            command.payload["configuration_id"], expected_revision=command.payload["expected_revision"],
            reason=command.payload["reason"], project_id=project_id,
            activation_generation=generation, transaction=transaction,
            authorization_provider=self._authorization_provider,
        )
        return self._success(value, "TCC device configuration revoked with trusted authorization.")


__all__ = ["TCCDeviceConfigurationCommandHandlers"]
