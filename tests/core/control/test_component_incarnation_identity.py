from __future__ import annotations

from uuid import UUID

import pytest

from core.control.component_capabilities import create_control_component
from core.control.configuration import ControlConfiguration
from core.control.logic import LadderProgram


def _program_with_component(instance_id: str | None = None) -> LadderProgram:
    program = LadderProgram("control")
    program.add_rung("r1")
    component = create_control_component("coil", "C-1", {})
    program.add_component(
        component,
        rung_id="r1",
        component_instance_id=instance_id,
    )
    return program


def test_new_component_registration_has_a_valid_incarnation_identity() -> None:
    program = _program_with_component()
    identity = program.engine.component_instance_id("C-1")
    assert str(UUID(identity)) == identity


def test_remove_then_add_same_component_id_creates_a_new_incarnation() -> None:
    program = _program_with_component()
    first_identity = program.engine.component_instance_id("C-1")
    program.remove_component("C-1")
    program.add_component(
        create_control_component("coil", "C-1", {}),
        rung_id="r1",
    )
    assert program.engine.component_instance_id("C-1") != first_identity


def test_restore_component_preserves_the_removed_incarnation() -> None:
    program = _program_with_component()
    first_identity = program.engine.component_instance_id("C-1")
    component = program.remove_component("C-1")
    program.restore_component(
        component,
        rung_id="r1",
        position=0,
        order=0,
        state=component.initial_state(),
        component_instance_id=first_identity,
    )
    assert program.engine.component_instance_id("C-1") == first_identity
    assert program.rungs()[0].elements[0].component_instance_id == first_identity


def test_control_schema_v2_round_trip_preserves_component_identity() -> None:
    configuration = ControlConfiguration(project_id="PROJECT-1", program=_program_with_component())
    payload = configuration.to_dict()
    restored = ControlConfiguration.from_dict(payload)
    assert payload["schema_version"] == 2
    assert restored.program.engine.component_instance_id("C-1") == (
        configuration.program.engine.component_instance_id("C-1")
    )


def test_control_schema_v1_migration_is_deterministic() -> None:
    configuration = ControlConfiguration(project_id="PROJECT-1", program=_program_with_component())
    legacy = configuration.to_dict()
    legacy["schema_version"] = 1
    for component in legacy["program"]["components"]:
        component.pop("component_instance_id")
    for rung in legacy["program"]["rungs"]:
        for element in rung["elements"]:
            element.pop("component_instance_id")

    first = ControlConfiguration.from_dict(legacy)
    second = ControlConfiguration.from_dict(legacy)
    first_id = first.program.engine.component_instance_id("C-1")
    assert first_id == second.program.engine.component_instance_id("C-1")
    assert first.to_dict()["schema_version"] == 2


def test_control_schema_v2_rejects_mismatched_ladder_incarnation_reference() -> None:
    configuration = ControlConfiguration(project_id="PROJECT-1", program=_program_with_component())
    payload = configuration.to_dict()
    payload["program"]["rungs"][0]["elements"][0]["component_instance_id"] = (
        "00000000-0000-0000-0000-000000000001"
    )
    with pytest.raises(ValueError, match="mismatched component_instance_id"):
        ControlConfiguration.from_dict(payload)
