from __future__ import annotations

import pytest

from core.application.tcc_device_configuration_service import TCCDeviceConfigurationService
from core.protection.tcc_device_configuration import TCCProjectConfiguration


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
