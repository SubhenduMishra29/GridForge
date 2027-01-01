"""Application-owned, activation-fenced TCC project configuration state.

The service exposes detached immutable snapshots to project persistence. Mutation
is intentionally reserved for Application command handlers added by the TCC
configuration workflow; project activation is the only bootstrap installation path.
"""
from __future__ import annotations

from threading import RLock

from core.protection.tcc_device_configuration import TCCProjectConfiguration


class TCCDeviceConfigurationService:
    def __init__(self) -> None:
        self._configuration: TCCProjectConfiguration | None = None
        self._project_id: str | None = None
        self._activation_generation = 0
        self._lock = RLock()

    @property
    def configuration(self) -> TCCProjectConfiguration | None:
        with self._lock:
            return self._configuration

    def activate(
        self,
        project_id: str | None,
        configuration: TCCProjectConfiguration | None,
        *,
        activation_generation: int,
    ) -> None:
        if isinstance(activation_generation, bool) or not isinstance(activation_generation, int) or activation_generation < 0:
            raise ValueError("activation_generation must be a non-negative integer.")
        if project_id is None:
            if configuration is not None:
                raise ValueError("A closed project cannot retain TCC configuration.")
        else:
            if not isinstance(project_id, str) or not project_id.strip():
                raise ValueError("project_id must be a non-empty string or None.")
            if configuration is None:
                configuration = TCCProjectConfiguration(project_id)
            if not isinstance(configuration, TCCProjectConfiguration):
                raise TypeError("configuration must be TCCProjectConfiguration or None.")
            if configuration.project_id != project_id:
                raise ValueError("TCC configuration belongs to a different project.")
        with self._lock:
            self._project_id = project_id
            self._configuration = configuration
            self._activation_generation = activation_generation

    def replace_configuration(
        self,
        expected: TCCProjectConfiguration,
        replacement: TCCProjectConfiguration,
        *,
        project_id: str,
        activation_generation: int,
        transaction,
    ) -> TCCProjectConfiguration:
        """Replace the active aggregate inside an existing Application command transaction."""
        if not isinstance(expected, TCCProjectConfiguration):
            raise TypeError("expected must be a TCCProjectConfiguration.")
        if not isinstance(replacement, TCCProjectConfiguration):
            raise TypeError("replacement must be a TCCProjectConfiguration.")
        if replacement.project_id != project_id or expected.project_id != project_id:
            raise ValueError("TCC configuration replacement belongs to a different project.")
        if not callable(getattr(transaction, "record_undo", None)):
            raise TypeError("transaction must support record_undo.")
        with self._lock:
            if (
                self._project_id != project_id
                or self._activation_generation != activation_generation
                or self._configuration is not expected
            ):
                raise RuntimeError("Stale TCC configuration replacement rejected.")
            if replacement == expected:
                raise ValueError("TCC configuration replacement must change the current aggregate.")
            current_by_key = {
                (item.equipment_id, item.device_family): item
                for item in expected.devices
            }
            replacement_by_key = {
                (item.equipment_id, item.device_family): item
                for item in replacement.devices
            }
            removed = set(current_by_key) - set(replacement_by_key)
            if removed:
                raise ValueError(
                    "TCC device configurations cannot be silently removed; revoke the exact record instead."
                )
            for key, current_item in current_by_key.items():
                next_item = replacement_by_key[key]
                if next_item.configuration_id != current_item.configuration_id:
                    raise ValueError("TCC configuration identity must remain stable across revisions.")
                if next_item != current_item and next_item.configuration_revision != current_item.configuration_revision + 1:
                    raise ValueError("Changed TCC configuration must advance its revision by exactly one.")
            self._configuration = replacement

            def undo() -> None:
                with self._lock:
                    if (
                        self._project_id != project_id
                        or self._activation_generation != activation_generation
                        or self._configuration is not replacement
                    ):
                        raise RuntimeError("Stale TCC configuration undo rejected.")
                    self._configuration = expected

            try:
                transaction.record_undo(undo)
            except Exception:
                self._configuration = expected
                raise
            return replacement

    def snapshot(self, project_id: str, activation_generation: int) -> TCCProjectConfiguration:
        with self._lock:
            if (
                self._configuration is None
                or self._project_id != project_id
                or self._configuration.project_id != project_id
                or self._activation_generation != activation_generation
            ):
                raise RuntimeError("TCC configuration snapshot does not match the active project generation.")
            # Rehydrate through the canonical serializer to detach nested values.
            return TCCProjectConfiguration.from_dict(self._configuration.to_dict())


__all__ = ["TCCDeviceConfigurationService"]
