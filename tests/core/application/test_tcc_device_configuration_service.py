from __future__ import annotations

import pytest

from core.application.tcc_device_configuration_service import TCCDeviceConfigurationService
from core.protection.tcc_device_configuration import (
    TCCConfiguredInput, TCCDeviceConfiguration, TCCInputSourceKind, TCCProjectConfiguration,
)


def test_tcc_configuration_service_requires_exact_project_generation():
    service = TCCDeviceConfigurationService()
    configuration = TCCProjectConfiguration("project-1")
    service.activate("project-1", configuration, activation_generation=4)

    assert service.snapshot("project-1", 4) == configuration
    with pytest.raises(RuntimeError, match="active project generation"):
        service.snapshot("project-1", 3)
    with pytest.raises(RuntimeError, match="active project generation"):
        service.snapshot("project-2", 4)


def test_tcc_configuration_service_detaches_snapshot_values():
    service = TCCDeviceConfigurationService()
    configuration = TCCProjectConfiguration("project-1")
    service.activate("project-1", configuration, activation_generation=1)

    first = service.snapshot("project-1", 1)
    second = service.snapshot("project-1", 1)

    assert first == second
    assert first is not configuration
    assert first is not second


def test_tcc_configuration_service_deactivation_clears_project_state():
    service = TCCDeviceConfigurationService()
    service.activate("project-1", TCCProjectConfiguration("project-1"), activation_generation=1)
    service.activate(None, None, activation_generation=2)

    assert service.configuration is None
    with pytest.raises(RuntimeError, match="active project generation"):
        service.snapshot("project-1", 1)


def test_tcc_configuration_service_rejects_cross_project_activation():
    service = TCCDeviceConfigurationService()
    with pytest.raises(ValueError, match="different project"):
        service.activate("project-1", TCCProjectConfiguration("project-2"), activation_generation=1)


class _Transaction:
    def __init__(self):
        self.undo_callbacks = []

    def record_undo(self, callback):
        self.undo_callbacks.append(callback)


def test_tcc_configuration_service_replacement_is_transactional_and_undoable():
    service = TCCDeviceConfigurationService()
    original = TCCProjectConfiguration("project-1")
    device = TCCDeviceConfiguration(
        configuration_id="cfg-1", project_id="project-1", equipment_id="breaker-1",
        configuration_revision=1, device_family="breaker", provider_id="provider.one",
        provider_version="1.0.0", plugin_id="plugin.one", manufacturer="Maker",
        model="Model-1", characteristic_id="curve-1", catalogue_revision="rev-1",
        inputs=(TCCConfiguredInput(
            "pickup", 100.0, "A", TCCInputSourceKind.ENGINEER_ENTERED,
        ),),
    )
    replacement = TCCProjectConfiguration("project-1", (device,))
    service.activate("project-1", original, activation_generation=7)
    transaction = _Transaction()

    service.replace_configuration(
        original, replacement, project_id="project-1",
        activation_generation=7, transaction=transaction,
    )
    assert service.configuration is replacement
    assert len(transaction.undo_callbacks) == 1

    transaction.undo_callbacks[0]()
    assert service.configuration is original


def test_tcc_configuration_service_rejects_stale_transactional_replacement():
    service = TCCDeviceConfigurationService()
    original = TCCProjectConfiguration("project-1")
    service.activate("project-1", original, activation_generation=7)

    with pytest.raises(RuntimeError, match="Stale TCC configuration replacement"):
        service.replace_configuration(
            original, TCCProjectConfiguration("project-1"),
            project_id="project-1", activation_generation=6,
            transaction=_Transaction(),
        )


def _device_configuration(revision):
    return TCCDeviceConfiguration(
        configuration_id="cfg-1", project_id="project-1", equipment_id="breaker-1",
        configuration_revision=revision, device_family="breaker", provider_id="provider.one",
        provider_version="1.0.0", plugin_id="plugin.one", manufacturer="Maker",
        model="Model-1", characteristic_id="curve-1", catalogue_revision="rev-1",
        inputs=(TCCConfiguredInput(
            "pickup", 100.0, "A", TCCInputSourceKind.ENGINEER_ENTERED,
        ),),
    )


def test_tcc_configuration_service_requires_revision_increment_for_changed_record():
    service = TCCDeviceConfigurationService()
    original = TCCProjectConfiguration("project-1", (_device_configuration(1),))
    changed_without_revision = TCCProjectConfiguration("project-1", (
        TCCDeviceConfiguration(
            configuration_id="cfg-1", project_id="project-1", equipment_id="breaker-1",
            configuration_revision=1, device_family="breaker", provider_id="provider.one",
            provider_version="1.0.0", plugin_id="plugin.one", manufacturer="Maker",
            model="Model-1", characteristic_id="curve-2", catalogue_revision="rev-1",
            inputs=(TCCConfiguredInput("pickup", 100.0, "A", TCCInputSourceKind.ENGINEER_ENTERED),),
        ),
    ))
    service.activate("project-1", original, activation_generation=7)

    with pytest.raises(ValueError, match="advance its revision"):
        service.replace_configuration(
            original, changed_without_revision, project_id="project-1",
            activation_generation=7, transaction=_Transaction(),
        )


def test_tcc_configuration_service_prevents_silent_device_removal():
    service = TCCDeviceConfigurationService()
    original = TCCProjectConfiguration("project-1", (_device_configuration(1),))
    service.activate("project-1", original, activation_generation=7)

    with pytest.raises(ValueError, match="cannot be silently removed"):
        service.replace_configuration(
            original, TCCProjectConfiguration("project-1"),
            project_id="project-1", activation_generation=7,
            transaction=_Transaction(),
        )
