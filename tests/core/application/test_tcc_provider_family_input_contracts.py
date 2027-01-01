from __future__ import annotations

import pytest

from core.application.tcc_provider_registry import (
    TCCProviderDescriptor,
    TCCProviderRegistry,
    TCCProviderResolutionError,
)
from core.protection.tcc_provider_contract import (
    TCCCharacteristicPoint,
    TCCCharacteristicRequest,
    TCCCharacteristicResult,
    TCCDeviceFamily,
    TCCProviderFamilyInputContract,
    TCCProviderInputDefinition,
    TCCScalarInput,
)


def _breaker_contract() -> TCCProviderFamilyInputContract:
    return TCCProviderFamilyInputContract(
        device_family=TCCDeviceFamily.BREAKER,
        inputs=(
            TCCProviderInputDefinition(
                name="rated_current",
                label="Breaker rated current",
                unit="A",
                minimum_value=1.0,
                maximum_value=6300.0,
            ),
            TCCProviderInputDefinition(
                name="long_time_delay",
                label="Long-time delay",
                unit="s",
                minimum_value=0.05,
                maximum_value=200.0,
            ),
        ),
    )


class _BreakerProvider:
    provider_id = "test.breaker.tcc"
    provider_version = "1.0.0"
    supported_families = frozenset({TCCDeviceFamily.BREAKER})

    def calculate(self, request: TCCCharacteristicRequest) -> TCCCharacteristicResult:
        return TCCCharacteristicResult(
            provider_id=self.provider_id,
            provider_version=self.provider_version,
            standard="TEST",
            characteristic_id="breaker-test",
            points=(
                TCCCharacteristicPoint(100.0, 1.0),
                TCCCharacteristicPoint(1000.0, 0.1),
            ),
        )


def _request(*inputs: TCCScalarInput) -> TCCCharacteristicRequest:
    return TCCCharacteristicRequest(
        device_id="breaker-1",
        project_id="project-1",
        configuration_revision="revision-1",
        device_family=TCCDeviceFamily.BREAKER,
        inputs=inputs,
    )


def test_family_input_definition_rejects_invalid_range() -> None:
    with pytest.raises(ValueError, match="minimum_value"):
        TCCProviderInputDefinition(
            "rated_current", "Rated current", "A",
            minimum_value=100.0, maximum_value=100.0,
        )


def test_family_contract_requires_exact_names_units_and_bounds() -> None:
    contract = _breaker_contract()
    contract.validate((
        TCCScalarInput("rated_current", 1600.0, "A"),
        TCCScalarInput("long_time_delay", 10.0, "s"),
    ))
    with pytest.raises(ValueError, match="unit"):
        contract.validate((
            TCCScalarInput("rated_current", 1600.0, "kA"),
            TCCScalarInput("long_time_delay", 10.0, "s"),
        ))
    with pytest.raises(ValueError, match="minimum"):
        contract.validate((
            TCCScalarInput("rated_current", 0.5, "A"),
            TCCScalarInput("long_time_delay", 10.0, "s"),
        ))
    with pytest.raises(ValueError, match="missing"):
        contract.validate((TCCScalarInput("rated_current", 1600.0, "A"),))


def test_descriptor_rejects_contract_for_unsupported_family() -> None:
    with pytest.raises(ValueError, match="unsupported provider families"):
        TCCProviderDescriptor(
            provider_id="test.breaker.tcc",
            provider_version="1.0.0",
            plugin_id="test.plugin",
            supported_families=frozenset({TCCDeviceFamily.FUSE}),
            input_contracts=(_breaker_contract(),),
        )


def test_registry_refuses_non_relay_calculation_without_declared_contract() -> None:
    registry = TCCProviderRegistry()
    registry.register(
        TCCProviderDescriptor(
            provider_id="test.breaker.tcc",
            provider_version="1.0.0",
            plugin_id="test.plugin",
            supported_families=frozenset({TCCDeviceFamily.BREAKER}),
        ),
        _BreakerProvider,
    )
    with pytest.raises(TCCProviderResolutionError, match="no declared typed input contract"):
        registry.calculate(_request(
            TCCScalarInput("rated_current", 1600.0, "A"),
            TCCScalarInput("long_time_delay", 10.0, "s"),
        ), provider_id="test.breaker.tcc")


def test_registry_validates_declared_family_contract_before_provider_call() -> None:
    registry = TCCProviderRegistry()
    registry.register(
        TCCProviderDescriptor(
            provider_id="test.breaker.tcc",
            provider_version="1.0.0",
            plugin_id="test.plugin",
            supported_families=frozenset({TCCDeviceFamily.BREAKER}),
            input_contracts=(_breaker_contract(),),
        ),
        _BreakerProvider,
    )
    result = registry.calculate(_request(
        TCCScalarInput("rated_current", 1600.0, "A"),
        TCCScalarInput("long_time_delay", 10.0, "s"),
    ), provider_id="test.breaker.tcc")
    assert result.characteristic_id == "breaker-test"
    with pytest.raises(TCCProviderResolutionError, match="input contract rejected"):
        registry.calculate(_request(
            TCCScalarInput("rated_current", 1600.0, "kA"),
            TCCScalarInput("long_time_delay", 10.0, "s"),
        ), provider_id="test.breaker.tcc")
