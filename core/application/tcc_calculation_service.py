"""Activation-fenced, commissioned-only TCC characteristic calculation.

Provider execution is delegated to the Application-owned registry. This service
never estimates missing settings, fabricates curves, or publishes a result if
the project/configuration/provider identity changes while a plugin is running.
"""
from __future__ import annotations

from core.protection.tcc_device_configuration import TCCConfigurationStatus
from core.protection.tcc_provider_contract import (
    TCCCharacteristicRequest, TCCDeviceFamily, TCCScalarInput, TCCTextInput,
)
from .tcc_coordination import TCCCoordinationEngine, TCCDeviceCurve


class TCCCalculationApplicationService:
    """Calculate exact commissioned configurations against one active study."""

    def __init__(
        self, *, configuration_service, provider_registry,
        scope_provider, association_validator,
        breaker_timing_evidence_service=None,
    ) -> None:
        if configuration_service is None or provider_registry is None:
            raise ValueError("TCC configuration service and provider registry are required.")
        if not callable(scope_provider) or not callable(association_validator):
            raise ValueError("TCC scope and canonical association validators are required.")
        self._configurations = configuration_service
        self._providers = provider_registry
        self._scope_provider = scope_provider
        self._association_validator = association_validator
        self._breaker_evidence = breaker_timing_evidence_service

    def calculate(self, study, *, configuration_ids=None):
        """Return a detached Protection-Study-bound coordination snapshot."""
        scope = self._scope_provider()
        if not isinstance(scope, tuple) or len(scope) != 2:
            raise RuntimeError("TCC calculation requires an active project generation.")
        project_id, generation = scope
        if not isinstance(project_id, str) or not project_id.strip():
            raise RuntimeError("TCC calculation requires a valid active project identity.")
        if getattr(study, "project_id", None) != project_id:
            raise RuntimeError("Protection Study belongs to a different active project.")
        before = self._configurations.snapshot(project_id, generation)
        selected = None if configuration_ids is None else frozenset(configuration_ids)
        if selected is not None and (not selected or any(not isinstance(x, str) or not x.strip() for x in selected)):
            raise ValueError("configuration_ids must be a non-empty collection of exact identities.")
        candidates = tuple(
            item for item in before.devices
            if item.status is TCCConfigurationStatus.COMMISSIONED
            and (selected is None or item.configuration_id in selected)
        )
        if selected is not None and {item.configuration_id for item in candidates} != set(selected):
            raise RuntimeError("One or more requested TCC configurations are missing, draft, or revoked.")
        if not candidates:
            raise RuntimeError("No commissioned TCC device configurations are available for calculation.")

        curves = []
        for config in candidates:
            if config.project_id != project_id or config.protection_element_id is None:
                raise RuntimeError("Commissioned TCC configuration lacks its exact project/Protection-function association.")
            if self._association_validator(config) is not True:
                raise RuntimeError("Canonical equipment/Protection association changed or cannot be verified.")
            family = TCCDeviceFamily(config.device_family)
            descriptor = self._providers.descriptor(config.provider_id)
            expected = (config.provider_id, config.provider_version, config.plugin_id)
            actual = (descriptor.provider_id, descriptor.provider_version, descriptor.plugin_id)
            if actual != expected or not descriptor.available or family not in descriptor.supported_families:
                raise RuntimeError("Commissioned TCC provider identity, version, plugin, availability, or family is stale.")
            request = TCCCharacteristicRequest(
                device_id=config.equipment_id,
                project_id=project_id,
                configuration_revision=str(config.configuration_revision),
                device_family=family,
                inputs=tuple(TCCScalarInput(item.name, item.value, item.unit) for item in config.inputs),
                manufacturer=config.manufacturer,
                equipment_model=config.model,
                characteristic_id=config.characteristic_id,
                catalogue_revision=config.catalogue_revision,
                attributes=tuple(TCCTextInput(item.name, item.value) for item in config.attributes),
            )
            result = self._providers.calculate(request, provider_id=config.provider_id)
            if (result.provider_id, result.provider_version, result.characteristic_id) != (
                config.provider_id, config.provider_version, config.characteristic_id
            ):
                raise RuntimeError("TCC provider result does not match the commissioned provider/characteristic identity.")
            if not result.source_evidence or not result.source_evidence_ids:
                raise RuntimeError("TCC provider result has no traceable source evidence; publication is blocked.")
            returned_evidence_ids = {item.evidence_id for item in result.source_evidence}
            if returned_evidence_ids != set(result.source_evidence_ids):
                raise RuntimeError("TCC provider source-evidence records do not exactly cover the declared evidence identities.")
            configured_evidence_ids = {item.evidence_id for item in config.evidence}
            if not returned_evidence_ids.issubset(configured_evidence_ids):
                raise RuntimeError("TCC provider source evidence is not linked to this commissioned configuration.")
            if config.manufacturer is not None and any(
                item.manufacturer.casefold() != config.manufacturer.casefold()
                or item.equipment_model.casefold() != config.model.casefold()
                for item in result.source_evidence
            ):
                raise RuntimeError("TCC provider source evidence manufacturer/model does not match the commissioned catalogue identity.")
            if family in {TCCDeviceFamily.OVERCURRENT_RELAY, TCCDeviceFamily.TRIP_UNIT} and not config.protection_element_id:
                raise RuntimeError("Relay/trip-unit TCC curve requires an exact Protection function identity.")
            curves.append(TCCDeviceCurve(
                device_id=config.equipment_id,
                device_family=family,
                characteristic=result,
                function_id=config.protection_element_id,
                breaker_id=config.equipment_id if family is TCCDeviceFamily.BREAKER else None,
                equipment_id=config.equipment_id,
            ))
            # Check provider registration after every potentially long-running plugin call.
            current_descriptor = self._providers.descriptor(config.provider_id)
            if (current_descriptor.provider_id, current_descriptor.provider_version, current_descriptor.plugin_id, current_descriptor.available) != (
                expected[0], expected[1], expected[2], True
            ):
                raise RuntimeError("TCC provider registration changed during calculation; result discarded.")

        after = self._configurations.snapshot(project_id, generation)
        if after != before or self._scope_provider() != scope:
            raise RuntimeError("Project activation or TCC configuration revision changed during calculation; result discarded.")
        evidence = ()
        if self._breaker_evidence is not None:
            evidence = tuple(self._breaker_evidence.records)
        return TCCCoordinationEngine.build(study, tuple(curves), evidence)


__all__ = ["TCCCalculationApplicationService"]
