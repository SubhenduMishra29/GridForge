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
            current_by_id = {
                item.configuration_id: item for item in expected.devices
            }
            replacement_by_id = {
                item.configuration_id: item for item in replacement.devices
            }
            removed = set(current_by_id) - set(replacement_by_id)
            if removed:
                raise ValueError(
                    "TCC configuration history cannot be silently removed; retain the exact record and revoke it."
                )
            for configuration_id, current_item in current_by_id.items():
                next_item = replacement_by_id[configuration_id]
                if (
                    next_item.project_id != current_item.project_id
                    or next_item.equipment_id != current_item.equipment_id
                    or next_item.device_family != current_item.device_family
                    or next_item.protection_element_id != current_item.protection_element_id
                ):
                    raise ValueError(
                        "TCC configuration identity cannot change across revisions."
                    )
                if (
                    next_item != current_item
                    and next_item.configuration_revision != current_item.configuration_revision + 1
                ):
                    raise ValueError("Changed TCC configuration must advance its revision by exactly one.")
            for configuration_id in set(replacement_by_id) - set(current_by_id):
                created = replacement_by_id[configuration_id]
                from core.protection.tcc_device_configuration import TCCConfigurationStatus
                if created.status is not TCCConfigurationStatus.DRAFT or created.configuration_revision != 1:
                    raise ValueError("New TCC configuration history entries must begin as revision-one drafts.")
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

    def create_configuration(self, configuration, *, project_id: str, activation_generation: int, transaction):
        """Create a new draft configuration under the active project transaction."""
        from core.protection.tcc_device_configuration import TCCDeviceConfiguration, TCCConfigurationStatus
        if not isinstance(configuration, TCCDeviceConfiguration):
            raise TypeError("configuration must be TCCDeviceConfiguration.")
        if configuration.status is not TCCConfigurationStatus.DRAFT:
            raise ValueError("New TCC device configurations must begin in draft status.")
        current = self.snapshot(project_id, activation_generation, detached=False)
        if configuration.project_id != project_id:
            raise ValueError("TCC configuration belongs to a different project.")
        from core.protection.tcc_device_configuration import TCCConfigurationStatus
        if any(
            item.equipment_id == configuration.equipment_id
            and item.device_family == configuration.device_family
            and item.protection_element_id == configuration.protection_element_id
            and item.status is not TCCConfigurationStatus.REVOKED
            for item in current.devices
        ):
            raise ValueError(
                "An active TCC configuration already exists for this exact equipment, device family and Protection function."
            )
        replacement = TCCProjectConfiguration(project_id, current.devices + (configuration,))
        self.replace_configuration(current, replacement, project_id=project_id,
                                   activation_generation=activation_generation, transaction=transaction)
        return configuration

    def update_configuration(self, configuration, *, expected_revision: int, project_id: str,
                             activation_generation: int, transaction):
        """Replace one draft configuration using revision compare-and-swap."""
        from core.protection.tcc_device_configuration import TCCDeviceConfiguration, TCCConfigurationStatus
        if not isinstance(configuration, TCCDeviceConfiguration):
            raise TypeError("configuration must be TCCDeviceConfiguration.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 1:
            raise ValueError("expected_revision must be a positive integer.")
        if configuration.status is not TCCConfigurationStatus.DRAFT:
            raise ValueError("Only draft TCC configurations may be edited.")
        current = self.snapshot(project_id, activation_generation, detached=False)
        existing = next((item for item in current.devices if item.configuration_id == configuration.configuration_id), None)
        if existing is None:
            raise KeyError("Unknown TCC configuration identity.")
        if existing.configuration_revision != expected_revision:
            raise RuntimeError("Stale TCC configuration revision; update rejected.")
        if (
            configuration.project_id != project_id
            or configuration.equipment_id != existing.equipment_id
            or configuration.device_family != existing.device_family
            or configuration.protection_element_id != existing.protection_element_id
        ):
            raise ValueError(
                "TCC configuration update cannot change project, equipment, device-family or Protection-function identity."
            )
        if configuration.configuration_revision != expected_revision + 1:
            raise ValueError("TCC configuration revision must advance exactly once.")
        if existing.status is not TCCConfigurationStatus.DRAFT:
            raise ValueError("Commissioned or revoked TCC configurations cannot be edited; create a controlled successor workflow.")
        devices = tuple(configuration if item.configuration_id == existing.configuration_id else item for item in current.devices)
        replacement = TCCProjectConfiguration(project_id, devices)
        self.replace_configuration(current, replacement, project_id=project_id,
                                   activation_generation=activation_generation, transaction=transaction)
        return configuration

    def commission_configuration(self, configuration_id: str, *, expected_revision: int,
                                project_id: str, activation_generation: int, transaction,
                                authorization_provider, provider_registry=None,
                                association_validator=None):
        """Commission only an exact draft after trusted identity and provider checks."""
        from dataclasses import replace
        from hashlib import sha256
        import json
        from core.protection.tcc_device_configuration import TCCConfigurationStatus
        from .commissioning_authorization import (
            CommissioningAuthorizationRequest, require_commissioning_authorization,
        )
        current = self.snapshot(project_id, activation_generation, detached=False)
        existing = next((item for item in current.devices if item.configuration_id == configuration_id), None)
        if existing is None:
            raise KeyError("Unknown TCC configuration identity.")
        if existing.configuration_revision != expected_revision or existing.status is not TCCConfigurationStatus.DRAFT:
            raise RuntimeError("Only the exact current draft revision can be commissioned.")
        if not existing.protection_element_id:
            raise RuntimeError("TCC commissioning requires an explicit Protection-function identity.")
        if any(not item.evidence_ids for item in existing.inputs):
            raise RuntimeError(
                "TCC commissioning is blocked: every scalar input must have directly linked evidence."
            )
        if provider_registry is None:
            raise RuntimeError("TCC commissioning is blocked until the canonical Application TCC provider registry is available.")
        descriptor = provider_registry.descriptor(existing.provider_id)
        if (descriptor.provider_id, descriptor.provider_version, descriptor.plugin_id) != (existing.provider_id, existing.provider_version, existing.plugin_id):
            raise RuntimeError("Configured TCC provider identity/version/plugin no longer matches the registered provider.")
        from core.protection.tcc_provider_contract import TCCDeviceFamily
        family = TCCDeviceFamily(existing.device_family)
        if family not in descriptor.supported_families or not descriptor.available:
            raise RuntimeError("Configured TCC provider is unavailable or does not support this device family.")
        try:
            input_contract = provider_registry.input_contract(existing.provider_id, family)
            from core.protection.tcc_provider_contract import TCCScalarInput, TCCTextInput
            input_contract.validate(
                tuple(TCCScalarInput(item.name, item.value, item.unit) for item in existing.inputs),
                tuple(TCCTextInput(item.name, item.value) for item in existing.attributes),
            )
        except (AttributeError, TypeError, ValueError, RuntimeError) as exc:
            raise RuntimeError(f"TCC commissioning is blocked by the provider's exact family input contract: {exc}") from exc
        if association_validator is None or association_validator(existing) is not True:
            raise RuntimeError("TCC commissioning is blocked: canonical Core equipment and Protection-function association could not be verified.")
        evidence_payload = json.dumps(existing.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        fingerprint = sha256(evidence_payload.encode("utf-8")).hexdigest()
        request = CommissioningAuthorizationRequest(
            action="APPROVE", project_id=project_id, activation_generation=activation_generation,
            scope_type="TCC_DEVICE_CONFIGURATION", scope_id=existing.configuration_id,
            evidence_revision=existing.configuration_revision, evidence_fingerprint=fingerprint,
        )
        authorization = require_commissioning_authorization(authorization_provider, request)
        commissioned = replace(
            existing, configuration_revision=expected_revision + 1,
            status=TCCConfigurationStatus.COMMISSIONED,
            prepared_by=authorization.prepared_by,
            verified_by=authorization.verified_by,
            approved_by=authorization.approved_by,
            commissioning_record_id=authorization.authorization_id,
        )
        replacement = TCCProjectConfiguration(project_id, tuple(
            commissioned if item.configuration_id == configuration_id else item for item in current.devices
        ))
        self.replace_configuration(current, replacement, project_id=project_id,
                                   activation_generation=activation_generation, transaction=transaction)
        return commissioned

    def revoke_configuration(self, configuration_id: str, *, expected_revision: int, reason: str,
                             project_id: str, activation_generation: int, transaction,
                             authorization_provider):
        """Revoke a commissioned configuration with an independently authorized audit action."""
        from dataclasses import replace
        from hashlib import sha256
        import json
        from core.protection.tcc_device_configuration import TCCConfigurationStatus
        from .commissioning_authorization import (
            CommissioningAuthorizationRequest, require_commissioning_authorization,
        )
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("TCC revocation requires an explicit reason.")
        current = self.snapshot(project_id, activation_generation, detached=False)
        existing = next((item for item in current.devices if item.configuration_id == configuration_id), None)
        if existing is None:
            raise KeyError("Unknown TCC configuration identity.")
        if existing.configuration_revision != expected_revision or existing.status is not TCCConfigurationStatus.COMMISSIONED:
            raise RuntimeError("Only the exact current commissioned revision can be revoked.")
        payload = {"configuration": existing.to_dict(), "reason": reason.strip()}
        fingerprint = sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
        request = CommissioningAuthorizationRequest(
            action="REVOKE", project_id=project_id, activation_generation=activation_generation,
            scope_type="TCC_DEVICE_CONFIGURATION", scope_id=existing.configuration_id,
            evidence_revision=existing.configuration_revision, evidence_fingerprint=fingerprint,
        )
        authorization = require_commissioning_authorization(authorization_provider, request)
        revoked = replace(
            existing, configuration_revision=expected_revision + 1,
            status=TCCConfigurationStatus.REVOKED,
            revoked_by=authorization.authenticated_principal_id,
            revocation_record_id=authorization.authorization_id,
            revocation_reason=reason.strip(),
        )
        replacement = TCCProjectConfiguration(project_id, tuple(
            revoked if item.configuration_id == configuration_id else item for item in current.devices
        ))
        self.replace_configuration(current, replacement, project_id=project_id,
                                   activation_generation=activation_generation, transaction=transaction)
        return revoked

    def snapshot(self, project_id: str, activation_generation: int, *, detached: bool = True) -> TCCProjectConfiguration:
        with self._lock:
            if (
                self._configuration is None
                or self._project_id != project_id
                or self._configuration.project_id != project_id
                or self._activation_generation != activation_generation
            ):
                raise RuntimeError("TCC configuration snapshot does not match the active project generation.")
            if not detached:
                # Internal command workflows retain the exact immutable aggregate
                # identity required by replace_configuration's compare-and-swap.
                return self._configuration
            # Public/read snapshots are detached through the canonical serializer.
            return TCCProjectConfiguration.from_dict(self._configuration.to_dict())


__all__ = ["TCCDeviceConfigurationService"]
