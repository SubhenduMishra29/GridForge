from __future__ import annotations

from datetime import datetime, timezone

import pytest

from core.application.tcc_device_configuration_service import TCCDeviceConfigurationService
from core.application.commissioning_authorization import CommissioningAuthorization
from core.application.commands.tcc_device_configuration_commands import (
    CreateTCCDeviceConfigurationCommand,
    UpdateTCCDeviceConfigurationCommand,
    CommissionTCCDeviceConfigurationCommand,
    RevokeTCCDeviceConfigurationCommand,
)
from core.application.tcc_device_configuration_handlers import TCCDeviceConfigurationCommandHandlers
from core.protection.tcc_device_configuration import (
    TCCConfigurationEvidence, TCCConfigurationStatus, TCCConfiguredInput,
    TCCDeviceConfiguration, TCCInputSourceKind, TCCProjectConfiguration,
)
from core.application.tcc_provider_registry import TCCProviderDescriptor
from core.protection.tcc_provider_contract import (
    TCCDeviceFamily, TCCProviderFamilyInputContract, TCCProviderInputDefinition,
)


class Transaction:
    def __init__(self):
        self.undo = []

    def record_undo(self, callback):
        self.undo.append(callback)


def configuration(revision=1, status=TCCConfigurationStatus.DRAFT, **updates):
    evidence = TCCConfigurationEvidence(
        "ev-1", TCCInputSourceKind.MANUFACTURER_PUBLICATION,
        "Manufacturer coordination guide", "Rev A", "p. 10", "Curve X",
        "https://vendor.example/guide.pdf",
    )
    values = dict(
        configuration_id="cfg-1", project_id="project-1", equipment_id="breaker-1",
        protection_element_id="protection-function-1",
        configuration_revision=revision, device_family="breaker",
        provider_id="provider.one", provider_version="1.0.0", plugin_id="plugin.one",
        manufacturer="Maker", model="Model X", characteristic_id="curve-x",
        catalogue_revision="2027.1",
        inputs=(TCCConfiguredInput(
            "pickup", 100.0, "A", TCCInputSourceKind.MANUFACTURER_PUBLICATION, ("ev-1",)
        ),),
        evidence=(evidence,), status=status,
    )
    values.update(updates)
    return TCCDeviceConfiguration(**values)


class ProviderRegistry:
    def descriptor(self, provider_id):
        assert provider_id == "provider.one"
        return TCCProviderDescriptor(
            "provider.one", "1.0.0", "plugin.one", frozenset({TCCDeviceFamily.BREAKER}),
            input_contracts=(TCCProviderFamilyInputContract(
                TCCDeviceFamily.BREAKER,
                (TCCProviderInputDefinition("pickup", "Pickup current", "A"),),
            ),),
        )

    def input_contract(self, provider_id, device_family):
        return self.descriptor(provider_id).input_contracts[0]


class AuthorizationProvider:
    def authorize_commissioning(self, request):
        return CommissioningAuthorization(
            authorization_id="auth-" + request.action.lower(),
            action=request.action, project_id=request.project_id,
            activation_generation=request.activation_generation,
            scope_type=request.scope_type, scope_id=request.scope_id,
            evidence_revision=request.evidence_revision,
            evidence_fingerprint=request.evidence_fingerprint,
            policy_id="policy.protection", authenticated_principal_id="engineer.approver",
            prepared_by="engineer.preparer" if request.action == "APPROVE" else None,
            verified_by="engineer.verifier" if request.action == "APPROVE" else None,
            approved_by="engineer.approver" if request.action == "APPROVE" else None,
            issued_at=datetime.now(timezone.utc).isoformat(),
            provider_reference="identity-provider:record-1",
        )


def make_handlers(service, registry=None, association_validator=lambda item: True):
    return TCCDeviceConfigurationCommandHandlers(
        service,
        scope_provider=lambda: ("project-1", 9),
        authorization_provider=AuthorizationProvider(),
        provider_registry_provider=lambda: registry,
        association_validator=association_validator,
    )


def test_tcc_commands_create_update_and_undo_with_revision_cas():
    service = TCCDeviceConfigurationService()
    service.activate("project-1", TCCProjectConfiguration("project-1"), activation_generation=9)
    handlers = make_handlers(service)
    create = CreateTCCDeviceConfigurationCommand(
        configuration=configuration(), project_id="project-1", activation_generation=9
    )
    tx = Transaction()
    handlers.handlers()[create.command_type](create, None, tx)
    assert service.configuration.devices == (configuration(),)
    tx.undo[0]()
    assert service.configuration.devices == ()

    tx = Transaction()
    handlers.handlers()[create.command_type](create, None, tx)
    changed = configuration(revision=2, characteristic_id="curve-y")
    update = UpdateTCCDeviceConfigurationCommand(
        configuration=changed, expected_revision=1,
        project_id="project-1", activation_generation=9,
    )
    tx = Transaction()
    handlers.handlers()[update.command_type](update, None, tx)
    assert service.configuration.devices[0].configuration_revision == 2


def test_tcc_commission_and_revoke_require_exact_provider_and_trusted_authorization():
    service = TCCDeviceConfigurationService()
    service.activate("project-1", TCCProjectConfiguration("project-1", (configuration(),)), activation_generation=9)
    handlers = make_handlers(service, ProviderRegistry()).handlers()

    commission = CommissionTCCDeviceConfigurationCommand(
        configuration_id="cfg-1", expected_revision=1,
        project_id="project-1", activation_generation=9,
    )
    result = handlers[commission.command_type](commission, None, Transaction())
    assert result.value.status is TCCConfigurationStatus.COMMISSIONED
    assert result.value.commissioning_record_id == "auth-approve"

    revoke = RevokeTCCDeviceConfigurationCommand(
        configuration_id="cfg-1", expected_revision=2, reason="Provider catalogue superseded.",
        project_id="project-1", activation_generation=9,
    )
    result = handlers[revoke.command_type](revoke, None, Transaction())
    assert result.value.status is TCCConfigurationStatus.REVOKED
    assert result.value.revocation_record_id == "auth-revoke"
    assert result.value.revocation_reason == "Provider catalogue superseded."


def test_tcc_commissioning_fails_closed_without_provider_registry():
    service = TCCDeviceConfigurationService()
    service.activate("project-1", TCCProjectConfiguration("project-1", (configuration(),)), activation_generation=9)
    handlers = make_handlers(service).handlers()
    command = CommissionTCCDeviceConfigurationCommand(
        configuration_id="cfg-1", expected_revision=1,
        project_id="project-1", activation_generation=9,
    )
    with pytest.raises(RuntimeError, match="provider registry"):
        handlers[command.command_type](command, None, Transaction())


def test_tcc_commissioning_fails_closed_without_core_association_validator():
    service = TCCDeviceConfigurationService()
    service.activate("project-1", TCCProjectConfiguration("project-1", (configuration(),)), activation_generation=9)
    handlers = make_handlers(service, ProviderRegistry(), association_validator=None).handlers()
    command = CommissionTCCDeviceConfigurationCommand(
        configuration_id="cfg-1", expected_revision=1,
        project_id="project-1", activation_generation=9,
    )
    with pytest.raises(RuntimeError, match="Core equipment"):
        handlers[command.command_type](command, None, Transaction())


def test_tcc_commands_reject_stale_project_generation_before_mutation():
    service = TCCDeviceConfigurationService()
    service.activate("project-1", TCCProjectConfiguration("project-1"), activation_generation=9)
    handlers = TCCDeviceConfigurationCommandHandlers(
        service, scope_provider=lambda: ("project-1", 10)
    ).handlers()
    command = CreateTCCDeviceConfigurationCommand(
        configuration=configuration(), project_id="project-1", activation_generation=9
    )
    with pytest.raises(RuntimeError, match="stale project activation"):
        handlers[command.command_type](command, None, Transaction())
    assert service.configuration.devices == ()
