"""Exact model/version dispatch for project-owned dynamic component configurations.

This registry validates model identity and model-specific configuration only.
It does not construct component physics or claim that a model is executable.
"""
from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from core.analysis.dynamic_model_association import DynamicComponentModelAssociation


class DynamicComponentFactoryError(ValueError):
    """Base error for dynamic-component model dispatch."""


class UnknownDynamicComponentModelError(DynamicComponentFactoryError):
    """Raised when an exact model ID/version has no registered factory."""


@runtime_checkable
class DynamicComponentModelFactory(Protocol):
    """Model-owned configuration validator registered by the Application."""

    @property
    def model_id(self) -> str: ...

    @property
    def model_version(self) -> str: ...

    def validate_configuration(self, configuration: Mapping[str, Any]) -> None: ...


class DynamicComponentModelFactoryRegistry:
    """Explicit exact-version factory catalogue; there are no implicit fallbacks."""

    def __init__(self) -> None:
        self._factories: dict[tuple[str, str], DynamicComponentModelFactory] = {}

    @staticmethod
    def _factory_key(factory: Any) -> tuple[str, str]:
        model_id = getattr(factory, "model_id", None)
        model_version = getattr(factory, "model_version", None)
        validator = getattr(factory, "validate_configuration", None)
        if not isinstance(model_id, str) or not model_id.strip():
            raise TypeError("Dynamic component factory must expose a non-empty model_id.")
        if not isinstance(model_version, str) or not model_version.strip():
            raise TypeError("Dynamic component factory must expose a non-empty model_version.")
        if not callable(validator):
            raise TypeError("Dynamic component factory must expose validate_configuration(configuration).")
        return model_id.strip(), model_version.strip()

    def register(self, factory: DynamicComponentModelFactory) -> None:
        key = self._factory_key(factory)
        if key in self._factories:
            raise DynamicComponentFactoryError(
                f"Dynamic component factory {key[0]!r} version {key[1]!r} is already registered."
            )
        self._factories[key] = factory

    def unregister(self, model_id: str, model_version: str, *, expected_factory: Any | None = None) -> bool:
        key = (str(model_id).strip(), str(model_version).strip())
        current = self._factories.get(key)
        if current is None or (expected_factory is not None and current is not expected_factory):
            return False
        del self._factories[key]
        return True

    def resolve(self, model_id: str, model_version: str) -> DynamicComponentModelFactory:
        key = (str(model_id).strip(), str(model_version).strip())
        if not all(key):
            raise DynamicComponentFactoryError("Exact model_id and model_version are required for dispatch.")
        factory = self._factories.get(key)
        if factory is None:
            raise UnknownDynamicComponentModelError(
                f"No dynamic component factory is registered for model {key[0]!r} version {key[1]!r}; "
                "execution is refused rather than selecting a different version or model."
            )
        return factory

    def validate_association(
        self, association: DynamicComponentModelAssociation
    ) -> DynamicComponentModelFactory:
        from core.analysis.dynamic_model_association import DynamicComponentModelAssociation

        if not isinstance(association, DynamicComponentModelAssociation):
            raise TypeError("association must be DynamicComponentModelAssociation.")
        factory = self.resolve(association.model_id, association.model_version)
        configuration = MappingProxyType(dict(association.configuration))
        try:
            result = factory.validate_configuration(configuration)
        except Exception as exc:
            raise DynamicComponentFactoryError(
                f"Configuration validation failed for component {association.component_id!r}, "
                f"model {association.model_id!r} version {association.model_version!r}: {exc}"
            ) from exc
        if result is not None:
            raise DynamicComponentFactoryError(
                f"Factory {association.model_id!r} version {association.model_version!r} "
                "must validate configuration without replacing or mutating the persisted configuration."
            )
        return factory

    def registered_versions(self, model_id: str | None = None) -> tuple[tuple[str, str], ...]:
        keys = tuple(sorted(self._factories))
        if model_id is None:
            return keys
        selected = str(model_id).strip()
        return tuple(key for key in keys if key[0] == selected)


__all__ = [
    "DynamicComponentFactoryError",
    "UnknownDynamicComponentModelError",
    "DynamicComponentModelFactory",
    "DynamicComponentModelFactoryRegistry",
]
