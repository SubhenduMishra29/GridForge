"""Application-owned discovery and lifecycle for plugin TCC providers.

Provider implementations remain in plugins. This registry stores explicit
plugin registrations, validates provider provenance and performs no curve
physics, persistence, or UI work.
"""
from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from typing import Callable

from core.protection.tcc_provider_contract import (
    TCCCharacteristicProvider,
    TCCCharacteristicRequest,
    TCCCharacteristicResult,
    TCCDeviceFamily,
    TCCProviderFamilyInputContract,
)


class TCCProviderRegistryError(RuntimeError):
    """Base error for TCC provider registration and resolution."""


class TCCProviderRegistrationError(TCCProviderRegistryError):
    """A provider registration is invalid, duplicated, or no longer owned."""


class TCCProviderResolutionError(TCCProviderRegistryError):
    """No registered provider can satisfy a characteristic request."""


@dataclass(frozen=True, slots=True)
class TCCProviderDescriptor:
    """Stable plugin/provider identity and declared family capability."""

    provider_id: str
    provider_version: str
    plugin_id: str
    supported_families: frozenset[TCCDeviceFamily]
    contract_version: str = "1.0.0"
    available: bool = True
    input_contracts: tuple[TCCProviderFamilyInputContract, ...] = ()

    def __post_init__(self) -> None:
        for name in ("provider_id", "provider_version", "plugin_id", "contract_version"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                raise ValueError(f"{name} must be a canonical non-empty string.")
        parts = self.provider_version.split(".")
        contract_parts = self.contract_version.split(".")
        for label, values in (("provider_version", parts), ("contract_version", contract_parts)):
            if len(values) != 3 or any(not item.isdigit() for item in values):
                raise ValueError(f"{label} must use MAJOR.MINOR.PATCH versioning.")
        if int(contract_parts[0]) != 1:
            raise ValueError("Unsupported TCC provider contract major version.")
        families = frozenset(self.supported_families)
        if not families or any(not isinstance(item, TCCDeviceFamily) for item in families):
            raise ValueError("supported_families must contain TCCDeviceFamily values.")
        object.__setattr__(self, "supported_families", families)
        if type(self.available) is not bool:
            raise TypeError("available must be bool.")
        if not isinstance(self.input_contracts, (tuple, list)):
            raise TypeError("input_contracts must be a tuple or list.")
        contracts = tuple(self.input_contracts)
        if any(not isinstance(item, TCCProviderFamilyInputContract) for item in contracts):
            raise TypeError("input_contracts must contain TCCProviderFamilyInputContract values.")
        contract_families = tuple(item.device_family for item in contracts)
        if len(contract_families) != len(set(contract_families)):
            raise ValueError("A provider may declare only one input contract per device family.")
        unsupported = set(contract_families) - set(families)
        if unsupported:
            raise ValueError(
                "Input contracts cannot declare unsupported provider families: "
                + ", ".join(sorted(item.value for item in unsupported))
            )
        object.__setattr__(self, "input_contracts", contracts)


TCCProviderFactory = Callable[[], TCCCharacteristicProvider]


@dataclass(frozen=True, slots=True)
class _Registration:
    descriptor: TCCProviderDescriptor
    factory: TCCProviderFactory
    provider: TCCCharacteristicProvider


class TCCProviderRegistry:
    """Thread-safe registry owned by one Application instance.

    Plugins register explicitly during their lifecycle. Unregistration is
    identity-checked so teardown cannot remove a replacement registration.
    """

    def __init__(self) -> None:
        self._registrations: dict[str, _Registration] = {}
        self._lock = RLock()

    def register(
        self, descriptor: TCCProviderDescriptor, factory: TCCProviderFactory
    ) -> None:
        if not isinstance(descriptor, TCCProviderDescriptor):
            raise TypeError("descriptor must be a TCCProviderDescriptor.")
        if not callable(factory):
            raise TypeError("provider factory must be callable.")
        try:
            provider = factory()
        except Exception as exc:
            raise TCCProviderRegistrationError(
                f"Provider {descriptor.provider_id!r} could not be created: {exc}"
            ) from exc
        if not isinstance(provider, TCCCharacteristicProvider):
            raise TCCProviderRegistrationError(
                "Provider must implement provider_id, provider_version, "
                "supported_families and calculate(request)."
            )
        if provider.provider_id != descriptor.provider_id:
            raise TCCProviderRegistrationError("Provider instance identity does not match its descriptor.")
        if provider.provider_version != descriptor.provider_version:
            raise TCCProviderRegistrationError("Provider instance version does not match its descriptor.")
        if frozenset(provider.supported_families) != descriptor.supported_families:
            raise TCCProviderRegistrationError("Provider family capabilities do not match its descriptor.")
        with self._lock:
            if descriptor.provider_id in self._registrations:
                raise TCCProviderRegistrationError(
                    f"TCC provider {descriptor.provider_id!r} is already registered."
                )
            self._registrations[descriptor.provider_id] = _Registration(
                descriptor, factory, provider
            )

    def unregister(
        self, provider_id: str, *, expected_factory: TCCProviderFactory | None = None
    ) -> None:
        with self._lock:
            registration = self._registrations.get(provider_id)
            if registration is None:
                raise TCCProviderRegistrationError(f"Unknown TCC provider {provider_id!r}.")
            if expected_factory is not None and registration.factory is not expected_factory:
                raise TCCProviderRegistrationError(
                    f"TCC provider {provider_id!r} is owned by a different factory."
                )
            del self._registrations[provider_id]

    def descriptors(
        self, plugin_id: str | None = None
    ) -> tuple[TCCProviderDescriptor, ...]:
        if plugin_id is not None and (
            not isinstance(plugin_id, str) or not plugin_id.strip()
        ):
            raise ValueError("plugin_id must be a non-empty string or None.")
        normalized_plugin_id = plugin_id.strip() if plugin_id is not None else None
        with self._lock:
            values = [
                item.descriptor for item in self._registrations.values()
                if normalized_plugin_id is None or item.descriptor.plugin_id == normalized_plugin_id
            ]
        return tuple(sorted(values, key=lambda item: (item.plugin_id, item.provider_id)))

    def descriptor(self, provider_id: str) -> TCCProviderDescriptor:
        with self._lock:
            try:
                return self._registrations[provider_id].descriptor
            except KeyError as exc:
                raise TCCProviderResolutionError(
                    f"Unknown TCC provider {provider_id!r}."
                ) from exc

    def input_contracts(
        self, provider_id: str
    ) -> tuple[TCCProviderFamilyInputContract, ...]:
        """Return the immutable family-specific input schemas for one provider."""
        return self.descriptor(provider_id).input_contracts

    def input_contract(
        self, provider_id: str, device_family: TCCDeviceFamily
    ) -> TCCProviderFamilyInputContract:
        if not isinstance(device_family, TCCDeviceFamily):
            raise TypeError("device_family must be a TCCDeviceFamily.")
        descriptor = self.descriptor(provider_id)
        for contract in descriptor.input_contracts:
            if contract.device_family is device_family:
                return contract
        raise TCCProviderResolutionError(
            f"Provider {provider_id!r} has no declared input contract for "
            f"device family {device_family.value!r}."
        )

    def resolve(
        self, request: TCCCharacteristicRequest, *, provider_id: str | None = None
    ) -> TCCCharacteristicProvider:
        if not isinstance(request, TCCCharacteristicRequest):
            raise TypeError("request must be a TCCCharacteristicRequest.")
        if provider_id is not None and (
            not isinstance(provider_id, str) or not provider_id.strip()
        ):
            raise ValueError("provider_id must be a non-empty string or None.")
        if provider_id is not None:
            provider_id = provider_id.strip()
        with self._lock:
            if provider_id is not None:
                registration = self._registrations.get(provider_id)
                candidates = () if registration is None else (registration,)
            else:
                candidates = tuple(
                    item for item in self._registrations.values()
                    if item.descriptor.available
                )
            matches = [
                item for item in candidates
                if item.descriptor.available
                and request.device_family in item.descriptor.supported_families
            ]
        if not matches:
            requested = provider_id or "any registered provider"
            raise TCCProviderResolutionError(
                f"No available TCC provider for family {request.device_family.value!r} "
                f"from {requested}."
            )
        if provider_id is None and len(matches) > 1:
            raise TCCProviderResolutionError(
                "Multiple TCC providers support this family; select an explicit provider "
                "to avoid nondeterministic resolution: "
                + ", ".join(sorted(item.descriptor.provider_id for item in matches))
            )
        return matches[0].provider

    def calculate(
        self, request: TCCCharacteristicRequest, *, provider_id: str | None = None
    ) -> TCCCharacteristicResult:
        if request.characteristic_id is None:
            raise TCCProviderResolutionError("An exact requested characteristic identity is mandatory for TCC calculation.")
        provider = self.resolve(request, provider_id=provider_id)
        descriptor = self.descriptor(provider.provider_id)
        contract = next(
            (item for item in descriptor.input_contracts if item.device_family is request.device_family),
            None,
        )
        if contract is None:
            if request.device_family is not TCCDeviceFamily.OVERCURRENT_RELAY:
                raise TCCProviderResolutionError(
                    f"Provider {provider.provider_id!r} has no declared typed input contract "
                    f"for device family {request.device_family.value!r}; calculation refused."
                )
        else:
            try:
                contract.validate(request.inputs, request.attributes)
            except (TypeError, ValueError) as exc:
                raise TCCProviderResolutionError(
                    f"Provider {provider.provider_id!r} input contract rejected the request: {exc}"
                ) from exc
        result = provider.calculate(request)
        if not isinstance(result, TCCCharacteristicResult):
            raise TCCProviderResolutionError(
                "TCC provider returned an unsupported characteristic result."
            )
        if (
            result.provider_id != provider.provider_id
            or result.provider_version != provider.provider_version
        ):
            raise TCCProviderResolutionError(
                "TCC result provider identity/version does not match the registered provider."
            )
        if result.request_identity != request.identity:
            raise TCCProviderResolutionError(
                "TCC result request identity does not exactly match device, project, family and configuration revision."
            )
        expected_catalogue_provenance = (
            ("request_manufacturer", request.manufacturer),
            ("request_equipment_model", request.equipment_model),
            ("request_characteristic_id", request.characteristic_id),
            ("request_catalogue_revision", request.catalogue_revision),
        )
        mismatches = tuple(
            field_name for field_name, expected_value in expected_catalogue_provenance
            if getattr(result, field_name) != expected_value
        )
        if mismatches:
            raise TCCProviderResolutionError(
                "TCC result is not bound to the exact requested manufacturer/model/characteristic/catalogue identity: "
                + ", ".join(mismatches) + "."
            )
        if result.characteristic_id != request.characteristic_id:
            raise TCCProviderResolutionError(
                "TCC result characteristic does not match the exact requested catalogue characteristic."
            )
        return result


__all__ = [
    "TCCProviderRegistryError",
    "TCCProviderRegistrationError",
    "TCCProviderResolutionError",
    "TCCProviderDescriptor",
    "TCCProviderRegistry",
]
