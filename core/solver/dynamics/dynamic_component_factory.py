"""Exact model/version dispatch and initialization for project-owned dynamic components.

The registry resolves only an exact model ID/version. It validates immutable
configuration, asks the registered factory to construct the matching physics
implementation, and verifies its initial state against a caller-supplied,
provenance-bound Power Flow stage context. It does not invent model defaults.
"""
from __future__ import annotations

from collections.abc import Mapping
import json
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from core.analysis.dynamic_model_association import DynamicComponentModelAssociation
    from core.solver.dynamics.component_contract import (
        DynamicComponent,
        DynamicInitializationResult,
        DynamicStageContext,
    )


class DynamicComponentFactoryError(ValueError):
    """Base error for dynamic-component model dispatch."""


class UnknownDynamicComponentModelError(DynamicComponentFactoryError):
    """Raised when an exact model ID/version has no registered factory."""


@runtime_checkable
class DynamicComponentModelFactory(Protocol):
    """Model-owned configuration validator and physics-component constructor."""

    @property
    def model_id(self) -> str: ...

    @property
    def model_version(self) -> str: ...

    def validate_configuration(self, configuration: Mapping[str, Any]) -> None: ...

    def create_component(
        self, association: "DynamicComponentModelAssociation"
    ) -> "DynamicComponent": ...


class DynamicComponentModelFactoryRegistry:
    """Explicit exact-version factory catalogue; there are no implicit fallbacks."""

    def __init__(self) -> None:
        self._factories: dict[tuple[str, str], DynamicComponentModelFactory] = {}

    @staticmethod
    def _factory_key(factory: Any) -> tuple[str, str]:
        model_id = getattr(factory, "model_id", None)
        model_version = getattr(factory, "model_version", None)
        validator = getattr(factory, "validate_configuration", None)
        creator = getattr(factory, "create_component", None)
        if not isinstance(model_id, str) or not model_id.strip():
            raise TypeError("Dynamic component factory must expose a non-empty model_id.")
        if not isinstance(model_version, str) or not model_version.strip():
            raise TypeError("Dynamic component factory must expose a non-empty model_version.")
        if not callable(validator):
            raise TypeError("Dynamic component factory must expose validate_configuration(configuration).")
        if not callable(creator):
            raise TypeError("Dynamic component factory must expose create_component(association).")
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
        self, association: "DynamicComponentModelAssociation"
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

    def create_and_initialize(
        self,
        association: "DynamicComponentModelAssociation",
        context: "DynamicStageContext",
    ) -> tuple["DynamicComponent", "DynamicInitializationResult"]:
        """Construct and equilibrium-initialize one exact component association.

        The caller must provide a detached stage context derived from the exact
        successful Power Flow snapshot and canonical terminal bindings. This
        method checks project/activation provenance and never synthesizes a
        missing operating point or accepts an unverified equilibrium.
        """
        from core.solver.dynamics.component_contract import (
            DynamicComponent,
            DynamicInitializationResult,
            DynamicStageContext,
            validate_initialization,
        )

        factory = self.validate_association(association)
        if not isinstance(context, DynamicStageContext):
            raise TypeError("context must be a detached DynamicStageContext.")
        expected_provenance = {
            "project_id": association.project_id,
            "activation_generation": str(association.activation_generation),
        }
        for key, expected in expected_provenance.items():
            if context.provenance.get(key) != expected:
                raise DynamicComponentFactoryError(
                    f"Dynamic component {association.component_id!r} initialization context "
                    f"does not match its exact {key} provenance."
                )
        required_context_fields = (
            "topology_revision",
            "power_flow_snapshot_id",
            "source_revision",
            "equipment_id",
            "terminal_role",
            "bus_id",
            "bus_voltage_base_kv",
            "system_power_base_mva",
            "voltage_convention",
        )
        missing_context_fields = tuple(
            key for key in required_context_fields
            if not str(context.provenance.get(key, "")).strip()
        )
        if missing_context_fields:
            raise DynamicComponentFactoryError(
                f"Dynamic component {association.component_id!r} initialization context "
                f"lacks required Power Flow provenance: {missing_context_fields!r}."
            )
        if (
            context.topology_revision != int(context.provenance["topology_revision"])
            or context.provenance["equipment_id"] != association.equipment_id
        ):
            raise DynamicComponentFactoryError(
                f"Dynamic component {association.component_id!r} context topology or Core equipment identity is inconsistent."
            )
        expected_terminal_key = json.dumps(
            [association.equipment_id, context.provenance["terminal_role"]],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        if set(context.terminal_voltages_pu) != {expected_terminal_key}:
            raise DynamicComponentFactoryError(
                f"Dynamic component {association.component_id!r} requires exactly its "
                "canonical equipment/terminal voltage key."
            )
        if not context.terminal_voltages_pu:
            raise DynamicComponentFactoryError(
                f"Dynamic component {association.component_id!r} initialization requires "
                "at least one exact Power Flow terminal voltage."
            )
        try:
            component = factory.create_component(association)
        except Exception as exc:
            raise DynamicComponentFactoryError(
                f"Factory construction failed for component {association.component_id!r}: {exc}"
            ) from exc
        if not isinstance(component, DynamicComponent):
            raise DynamicComponentFactoryError(
                f"Factory for {association.model_id!r} version {association.model_version!r} "
                "did not return a component implementing the canonical DynamicComponent contract."
            )
        if component.identity != association.identity:
            raise DynamicComponentFactoryError(
                f"Constructed component identity for {association.component_id!r} does not "
                "match the persisted model ID/version and component identity."
            )
        try:
            initialization = component.initialize(context)
        except Exception as exc:
            raise DynamicComponentFactoryError(
                f"Initial-state construction failed for component {association.component_id!r}: {exc}"
            ) from exc
        if not isinstance(initialization, DynamicInitializationResult):
            raise DynamicComponentFactoryError(
                f"Component {association.component_id!r} did not return DynamicInitializationResult."
            )
        try:
            validate_initialization(component, initialization)
        except Exception as exc:
            raise DynamicComponentFactoryError(
                f"Initial-state/equilibrium validation failed for component "
                f"{association.component_id!r}: {exc}"
            ) from exc
        if initialization.equilibrium_residual_norm > initialization.equilibrium_tolerance:
            raise DynamicComponentFactoryError(
                f"Component {association.component_id!r} equilibrium residual exceeds tolerance."
            )
        missing_provenance = {
            key: value
            for key, value in context.provenance.items()
            if initialization.provenance.get(key) != value
        }
        if missing_provenance:
            raise DynamicComponentFactoryError(
                f"Component {association.component_id!r} initialization evidence does not "
                f"echo the exact Power Flow/context provenance fields: {tuple(sorted(missing_provenance))!r}."
            )
        return component, initialization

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
