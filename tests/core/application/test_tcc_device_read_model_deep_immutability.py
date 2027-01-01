from __future__ import annotations

import pytest

from core.application.read_models import ElementReadModel
from core.application.tcc_device_read_model import TCCDeviceEquipmentReadModel
from core.protection.tcc_provider_contract import TCCDeviceFamily


def _element(attributes):
    return ElementReadModel(
        object_id="breaker-1", element_type="BREAKER",
        labels={"name": "Main breaker"}, connectivity_refs=(),
        attributes=attributes,
    )


def test_tcc_equipment_projection_recursively_detaches_and_freezes_nested_values():
    source = {"nested": {"samples": [1, {"value": 2}], "states": {"closed", "open"}}}
    projection = TCCDeviceEquipmentReadModel.from_element(
        _element(source), project_id="project-1", configuration_revision="rev-1",
    )
    source["nested"]["samples"][1]["value"] = 99
    source["nested"]["states"].add("tripped")

    nested = projection.source_attributes["nested"]
    assert nested["samples"][1]["value"] == 2
    assert nested["states"] == frozenset({"closed", "open"})
    assert projection.tcc_input_status == "NOT_CONFIGURED"
    with pytest.raises(TypeError):
        nested["new"] = "mutation"
    with pytest.raises(TypeError):
        nested["samples"][1]["value"] = 4


def test_tcc_equipment_projection_rejects_non_string_nested_mapping_keys():
    with pytest.raises(TypeError, match="keys must be strings"):
        TCCDeviceEquipmentReadModel.from_element(
            _element({"nested": {1: "invalid"}}),
            project_id="project-1", configuration_revision="rev-1",
        )


def test_tcc_equipment_projection_rejects_opaque_mutable_values():
    class MutableOpaque:
        pass

    with pytest.raises(TypeError, match="unsupported mutable or opaque"):
        TCCDeviceEquipmentReadModel.from_element(
            _element({"nested": MutableOpaque()}),
            project_id="project-1", configuration_revision="rev-1",
        )


def test_tcc_equipment_projection_does_not_infer_unsupported_families():
    element = ElementReadModel(
        object_id="transformer-1", element_type="TRANSFORMER",
        labels={}, connectivity_refs=(), attributes={},
    )
    with pytest.raises(ValueError, match="no family is inferred"):
        TCCDeviceEquipmentReadModel.from_element(
            element, project_id="project-1", configuration_revision="rev-1",
        )


def test_tcc_equipment_projection_preserves_exact_breaker_identity_and_family():
    projection = TCCDeviceEquipmentReadModel.from_element(
        _element({"in_service": True}),
        project_id="project-1", configuration_revision="rev-1",
    )
    assert projection.equipment_id == "breaker-1"
    assert projection.device_family is TCCDeviceFamily.BREAKER
    assert projection.in_service is True
    assert projection.tcc_input_status == "NOT_CONFIGURED"
