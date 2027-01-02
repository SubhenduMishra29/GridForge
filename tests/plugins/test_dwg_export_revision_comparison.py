from dataclasses import replace

import pytest

from plugins.dwg_export.drawing_plan import (
    DrawingDocumentMetadata,
    DrawingEntity,
    DrawingPlan,
    SymbolProfile,
)
from plugins.dwg_export.revision_comparison import compare_drawing_plans


def _plan(*, revision: str, entities: tuple[DrawingEntity, ...],
          metadata: DrawingDocumentMetadata | None = None,
          project_id: str = "project-1", units: str = "mm") -> DrawingPlan:
    return DrawingPlan(
        project_id=project_id,
        export_id=f"export-{revision}",
        source_revision=revision,
        symbol_profile=SymbolProfile.ANSI_IEEE,
        drawing_types=("sld",),
        entities=entities,
        units=units,
        coordinate_system="world",
        source_kind="sld_export_snapshot",
        source_id="document-1",
        source_document_id="document-1",
        document_metadata=metadata,
        schema_version=2 if metadata is not None else 1,
    )


def _entity(entity_id: str, *, x: int = 0, layer: str = "WIRING") -> DrawingEntity:
    return DrawingEntity(
        entity_id=entity_id,
        kind="LINE",
        layer=layer,
        geometry={"start": [x, 0], "end": [x + 10, 0]},
        metadata={"source": "sld"},
    )


def test_compare_drawing_plans_reports_stable_added_removed_and_modified_entities():
    before = _plan(revision="r1", entities=(_entity("keep", x=0), _entity("remove")))
    after = _plan(revision="r2", entities=(_entity("keep", x=5), _entity("add")))

    diff = compare_drawing_plans(before, after)

    assert diff.has_changes
    assert [item.entity_id for item in diff.added_entities] == ["add"]
    assert [item.entity_id for item in diff.removed_entities] == ["remove"]
    assert [item.entity_id for item in diff.modified_entities] == ["keep"]
    assert diff.modified_entities[0].changed_fields == ("geometry",)


def test_compare_drawing_plans_reports_title_block_field_changes():
    before_meta = DrawingDocumentMetadata(
        project_name="Plant", project_id="project-1", drawing_number="E-001",
        title="Single Line", revision="A",
    )
    after_meta = replace(before_meta, revision="B", status="For Review")
    before = _plan(revision="r1", entities=(), metadata=before_meta)
    after = _plan(revision="r2", entities=(), metadata=after_meta)

    diff = compare_drawing_plans(before, after)

    assert [item.field_name for item in diff.field_changes] == [
        "document_metadata.revision", "document_metadata.status"
    ]


def test_compare_drawing_plans_rejects_different_project_or_coordinate_frame():
    before = _plan(revision="r1", entities=())
    with pytest.raises(ValueError, match="project_id"):
        compare_drawing_plans(before, _plan(
            revision="r2", entities=(), project_id="other-project"
        ))
    with pytest.raises(ValueError, match="units"):
        compare_drawing_plans(before, _plan(
            revision="r2", entities=(), units="inch"
        ))


def test_compare_drawing_plans_rejects_duplicate_entity_ids():
    duplicate = _plan(revision="r1", entities=(_entity("same"), _entity("same")))
    clean = _plan(revision="r2", entities=(_entity("same"),))
    with pytest.raises(ValueError, match="duplicate entity identity"):
        compare_drawing_plans(duplicate, clean)
