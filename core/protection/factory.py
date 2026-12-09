"""Canonical runtime construction boundary for protection functions."""

from __future__ import annotations

import inspect
from typing import Any, Mapping, get_type_hints

from .function_catalog import ProtectionFunctionStatus, get_protection_function
from .protection_element import ProtectionElement
from .relay_base import RelayBase


class ProtectionFactory:
    """Construct configured RelayBase/ProtectionElement compositions.

    Function selection is delegated exclusively to the canonical function
    catalog. The factory owns construction only; it does not become a second
    function registry or runtime orchestration system.
    """

    @staticmethod
    def _settings_type(implementation: type[RelayBase]) -> type[Any] | None:
        try:
            hints = get_type_hints(implementation.__init__)
        except (NameError, TypeError):
            hints = getattr(implementation.__init__, "__annotations__", {})
        candidate = hints.get("settings")
        return candidate if isinstance(candidate, type) else None

    @classmethod
    def _build_settings(cls, implementation: type[RelayBase], settings: Any) -> Any:
        if settings is None:
            raise ValueError(f"Protection function {implementation.__name__} requires settings.")
        if not isinstance(settings, Mapping):
            return settings
        settings_type = cls._settings_type(implementation)
        if settings_type is None:
            return dict(settings)
        values = dict(settings)
        polarization = values.pop("directional_polarization", None)
        if polarization is not None:
            if not isinstance(polarization, Mapping):
                raise ValueError("directional_polarization must be a validated mapping.")
            if implementation.__name__ != "DirectionalRelay":
                raise ValueError("directional_polarization is supported only by the ANSI 67 DirectionalRelay.")
            translated = {
                "current_phase": polarization.get("current_phase"),
                "voltage_phase_pair": polarization.get("voltage_phase_pair"),
                "characteristic": polarization.get("characteristic"),
                "forward_angle": polarization.get("forward_angle_deg"),
                "tolerance": polarization.get("operating_tolerance_deg"),
            }
            for name, value in translated.items():
                if name in values and values[name] != value:
                    raise ValueError(f"Conflicting legacy and schema-2 ANSI 67 setting for {name!r}.")
                values[name] = value
        try:
            return settings_type(**values)
        except TypeError as exc:
            raise ValueError(
                f"Invalid settings for {implementation.__name__}: {exc}"
            ) from exc

    @classmethod
    def create_element(
        cls,
        *,
        relay: Any,
        element_id: str,
        function_code: str,
        relay_inputs: Mapping[str, Any],
        settings: Any,
        enabled: bool = True,
        blocked: bool = False,
        name: str = "",
        priority: int = 0,
        metadata: Mapping[str, Any] | None = None,
    ) -> ProtectionElement:
        spec = get_protection_function(function_code)
        if spec.status is not ProtectionFunctionStatus.IMPLEMENTED or spec.implementation is None:
            raise ValueError(f"Protection function {spec.code} is not implemented.")
        implementation = spec.implementation
        if not issubclass(implementation, RelayBase):
            raise TypeError(f"Catalog implementation for {spec.code} is not a RelayBase.")
        function_settings = cls._build_settings(implementation, settings)
        function = implementation(
            relay,
            element_id=element_id,
            relay_inputs=relay_inputs,
            settings=function_settings,
            enabled=enabled,
            blocked=blocked,
        )
        return ProtectionElement(
            id=element_id,
            relay=relay,
            function=function,
            function_type=spec.code,
            name=name or spec.name,
            enabled=enabled,
            priority=priority,
            metadata=metadata,
        )


__all__ = ["ProtectionFactory"]
