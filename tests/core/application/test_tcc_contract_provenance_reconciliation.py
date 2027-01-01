from __future__ import annotations

from dataclasses import replace

import pytest

from core.application.tcc_provider_registry import (
    TCCProviderDescriptor, TCCProviderRegistry, TCCProviderResolutionError,
)
from core.protection.tcc_device_configuration import (
    TCCConfigurationEvidence, TCCConfiguredInput, TCCConfigurationStatus,
    TCCDeviceConfiguration, TCCInputSourceKind,
)
from core.protection.tcc_provider_contract import (
    TCCCharacteristicPoint, TCCCharacteristicRequest, TCCCharacteristicResult,
    TCCDeviceFamily, TCCOperatingBand, TCCProviderFamilyInputContract,
    TCCProviderInputDefinition, TCCScalarInput, TCCTextInput,
)


def _draft(**changes):
    values = dict(
        configuration_id="cfg-1", project_id="project-1", equipment_id="breaker-1",
        configuration_revision=1, device_family="breaker", provider_id="provider.test",
        provider_version="1.0.0", plugin_id="plugin.test", manufacturer="Vendor",
        model="Model-A", characteristic_id="curve-A", catalogue_revision="Rev-1",
        inputs=(TCCConfiguredInput("rated_current", 400.0, "A", TCCInputSourceKind.ENGINEER_ENTERED),),
        protection_element_id="protection-function-1",
    )
    values.update(changes)
    return TCCDeviceConfiguration(**values)


def test_input_evidence_source_kind_must_match_exact_referenced_record():
    evidence = TCCConfigurationEvidence(
        "evidence-1", TCCInputSourceKind.STANDARD_PUBLICATION,
        "Standard", "Rev-1", "page 4", "table 2",
    )
    configured = TCCConfiguredInput(
        "rated_current", 400.0, "A", TCCInputSourceKind.MANUFACTURER_PUBLICATION,
        ("evidence-1",),
    )
    with pytest.raises(ValueError, match="source kind does not match"):
        _draft(inputs=(configured,), evidence=(evidence,))


@pytest.mark.parametrize("mutation", ["missing", "unknown"])
def test_schema_14_tcc_device_deserialization_rejects_missing_or_unknown_fields(mutation):
    payload = _draft().to_dict()
    if mutation == "missing":
        payload.pop("approved_by")
    else:
        payload["unexpected_field"] = "not-allowed"
    with pytest.raises(ValueError, match="mandatory schema-14"):
        TCCDeviceConfiguration.from_dict(payload)


def test_family_contract_validates_scalar_and_text_inputs_together():
    contract = TCCProviderFamilyInputContract(
        TCCDeviceFamily.BREAKER,
        (TCCProviderInputDefinition("rated_current", "Rated current", "A", 1.0, 6300.0),),
        text_inputs=("trip_unit_curve",),
    )
    contract.validate(
        (TCCScalarInput("rated_current", 400.0, "A"),),
        (TCCTextInput("trip_unit_curve", "LSIG"),),
    )
    with pytest.raises(ValueError, match="textual input names"):
        contract.validate(
            (TCCScalarInput("rated_current", 400.0, "A"),),
            (TCCTextInput("unexpected", "LSIG"),),
        )


def test_nominal_curve_time_must_lie_inside_each_operating_band():
    with pytest.raises(ValueError, match="nominal operating time"):
        TCCCharacteristicResult(
            provider_id="provider.test", provider_version="1.0.0", standard="TEST",
            characteristic_id="curve-A",
            points=(TCCCharacteristicPoint(100.0, 5.0), TCCCharacteristicPoint(1000.0, 1.0)),
            operating_band=(TCCOperatingBand(100.0, 1.0, 4.0), TCCOperatingBand(1000.0, 0.5, 1.5)),
        )


class _EchoProvider:
    provider_id = "provider.test"
    provider_version = "1.0.0"
    supported_families = frozenset({TCCDeviceFamily.BREAKER})

    def __init__(self, *, mismatch=False):
        self.mismatch = mismatch

    def calculate(self, request):
        identity = request.identity
        if self.mismatch:
            identity = replace(identity, device_id="other-device")
        return TCCCharacteristicResult(
            provider_id=self.provider_id, provider_version=self.provider_version,
            standard="TEST", characteristic_id=request.characteristic_id,
            points=(TCCCharacteristicPoint(100.0, 5.0), TCCCharacteristicPoint(1000.0, 1.0)),
            request_identity=identity,
        )


def _descriptor(provider):
    return TCCProviderDescriptor(
        provider_id=provider.provider_id, provider_version=provider.provider_version,
        plugin_id="plugin.test", supported_families=provider.supported_families,
        input_contracts=(TCCProviderFamilyInputContract(
            TCCDeviceFamily.BREAKER,
            (TCCProviderInputDefinition("rated_current", "Rated current", "A"),),
        ),),
    )


def _request():
    return TCCCharacteristicRequest(
        device_id="breaker-1", project_id="project-1", configuration_revision="7",
        device_family=TCCDeviceFamily.BREAKER,
        inputs=(TCCScalarInput("rated_current", 400.0, "A"),),
        characteristic_id="curve-A",
    )


def test_registry_requires_exact_request_result_identity_and_characteristic():
    registry = TCCProviderRegistry()
    provider = _EchoProvider()
    registry.register(_descriptor(provider), lambda: provider)
    result = registry.calculate(_request(), provider_id=provider.provider_id)
    assert result.request_identity == _request().identity
    assert result.characteristic_id == "curve-A"


def test_registry_rejects_cross_device_result_reuse():
    registry = TCCProviderRegistry()
    provider = _EchoProvider(mismatch=True)
    registry.register(
        TCCProviderDescriptor(
            provider_id=provider.provider_id, provider_version=provider.provider_version,
            plugin_id="plugin.test", supported_families=provider.supported_families,
        ),
        lambda: provider,
    )
    with pytest.raises(TCCProviderResolutionError, match="request identity"):
        registry.calculate(_request(), provider_id=provider.provider_id)
