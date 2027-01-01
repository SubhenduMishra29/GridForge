from types import MappingProxyType

import pytest

from core.application.read_models import (
    ConfigurationReviewReadModel,
    ElementReadModel,
)
from core.application.tcc_device_read_model import TCCDeviceEquipmentReadModel
from core.protection.tcc_provider_contract import TCCDeviceFamily


def _element(element_type="breaker", *, reviews=(), attributes=None):
    return ElementReadModel(
        object_id="equipment-17",
        element_type=element_type,
        labels=MappingProxyType({"name": "QF-17"}),
        connectivity_refs=(),
        attributes=MappingProxyType(attributes or {"in_service": True, "interrupting_ka": 25.0}),
        configuration_reviews=tuple(reviews),
    )


def test_breaker_projection_preserves_canonical_identity_and_source_attributes():
    result = TCCDeviceEquipmentReadModel.from_element(
        _element(), project_id="project-1", configuration_revision="r12"
    )
    assert result.equipment_id == "equipment-17"
    assert result.display_name == "QF-17"
    assert result.device_family is TCCDeviceFamily.BREAKER
    assert result.source_attributes["interrupting_ka"] == 25.0
    assert result.in_service is True
    assert result.tcc_input_status == "NOT_CONFIGURED"


def test_fuse_projection_uses_exact_family_without_guessing():
    result = TCCDeviceEquipmentReadModel.from_element(
        _element("fuse"), project_id="project-1", configuration_revision="r1"
    )
    assert result.device_family is TCCDeviceFamily.FUSE


def test_configuration_review_state_is_preserved_but_not_treated_as_tcc_commissioning():
    review = ConfigurationReviewReadModel(
        record_id="review-1",
        status="pending",
        field_dispositions={"rated_current_a": {"kind": "confirm_source"}},
    )
    result = TCCDeviceEquipmentReadModel.from_element(
        _element(reviews=(review,)),
        project_id="project-1",
        configuration_revision="r2",
    )
    assert result.configuration_review_status == "pending"
    assert result.configuration_review_id == "review-1"
    assert result.tcc_input_status == "NOT_CONFIGURED"


@pytest.mark.parametrize("element_type", ["relay", "motor", "transformer", "recloser", "trip_unit"])
def test_unsupported_or_associated_equipment_family_is_not_inferred(element_type):
    with pytest.raises(ValueError, match="no family is inferred"):
        TCCDeviceEquipmentReadModel.from_element(
            _element(element_type), project_id="project-1", configuration_revision="r1"
        )


def test_read_model_is_immutable_and_rejects_uncommissioned_input_status():
    result = TCCDeviceEquipmentReadModel.from_element(
        _element(), project_id="project-1", configuration_revision="r1"
    )
    with pytest.raises(TypeError):
        result.source_attributes["interrupting_ka"] = 50
    with pytest.raises(ValueError, match="dedicated commissioned input contract"):
        TCCDeviceEquipmentReadModel(
            project_id="p", configuration_revision="r", equipment_id="e",
            equipment_type="breaker", device_family=TCCDeviceFamily.BREAKER,
            display_name="QF", source_attributes={}, configuration_review_status="not_recorded",
            configuration_review_id=None, in_service=True, tcc_input_status="READY",
        )
