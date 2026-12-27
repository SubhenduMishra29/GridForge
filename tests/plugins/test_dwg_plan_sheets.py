from __future__ import annotations

from types import SimpleNamespace

from plugins.dwg_export import (
    ApplicationDrawingSnapshot,
    DrawingDocumentMetadata,
    DrawingPlan,
    DrawingPlanFactory,
    DrawingSheet,
    SymbolProfile,
    compare_drawing_plans,
    drawing_plan_to_dict,
    serialize_drawing_plan,
)
from plugins.dwg_export.backends.oda_file_converter import ODAFileConverterBackend


def _metadata() -> DrawingDocumentMetadata:
    return DrawingDocumentMetadata(
        project_name="Plant Unit 01",
        project_id="project-001",
        drawing_number="GF-EL-001",
        title="Main Single Line Diagram",
        sheet_size="A1",
        scale="1:1",
    )


def _sheet(
    sheet_id: str,
    sequence: int,
    sheet_number: str,
    *,
    title: str | None = None,
    center: tuple[float, float] = (0.0, 0.0),
    height: float = 1000.0,
    scale: str = "1:1",
    orientation: str = "landscape",
    model_extents: tuple[float, float, float, float] | None = None,
) -> DrawingSheet:
    return DrawingSheet(
        sheet_id=sheet_id,
        sequence=sequence,
        sheet_number=sheet_number,
        title=title or f"Sheet {sheet_number}",
        sheet_size="A1",
        scale=scale,
        view_center=center,
        view_height=height,
        orientation=orientation,
        model_extents=model_extents,
    )


def _plan(sheets: tuple[DrawingSheet, ...], *, revision: str = "R0") -> DrawingPlan:
    schema_version = 4 if sheets and all(sheet.model_extents is not None for sheet in sheets) else 3
    return DrawingPlan(
        project_id="project-001",
        export_id=f"export-{revision}",
        source_revision=revision,
        symbol_profile=SymbolProfile.IEC_60617,
        drawing_types=("sld",),
        entities=(),
        schema_version=schema_version,
        document_metadata=_metadata(),
        sheets=sheets,
    )


def test_schema_v3_canonicalizes_sheets_and_serializes_explicit_viewports():
    second = _sheet("sheet-002", 2, "02", center=(500.0, 0.0), height=500.0)
    first = _sheet("sheet-001", 1, "01")
    plan = _plan((second, first))

    assert tuple(sheet.sheet_id for sheet in plan.sheets) == ("sheet-001", "sheet-002")
    payload = drawing_plan_to_dict(plan)
    assert [sheet["sheet_number"] for sheet in payload["sheets"]] == ["01", "02"]
    assert payload["sheets"][1]["view_center"] == [500.0, 0.0]
    assert '"sheets"' in serialize_drawing_plan(plan)
    manifest = ODAFileConverterBackend._build_export_manifest(
        plan,
        SimpleNamespace(schema_version=1, catalogue_version="test-1", fingerprint="a" * 64),
        "ACAD2018",
    )
    assert manifest["drawing_plan_schema_version"] == 3
    assert manifest["sheets"][1]["sheet_id"] == "sheet-002"


def test_legacy_schema_two_serialization_remains_single_sheet_compatible():
    legacy = DrawingPlan(
        project_id="project-001",
        export_id="legacy-export",
        source_revision="R0",
        symbol_profile=SymbolProfile.IEC_60617,
        drawing_types=("sld",),
        entities=(),
        schema_version=2,
        document_metadata=_metadata(),
    )

    assert "sheets" not in drawing_plan_to_dict(legacy)


def test_schema_v3_requires_metadata_and_sheets_and_rejects_duplicate_identity():
    import pytest

    with pytest.raises(ValueError, match="requires document metadata and at least one sheet"):
        DrawingPlan(
            project_id="project-001",
            export_id="invalid",
            source_revision="R0",
            symbol_profile=SymbolProfile.IEC_60617,
            drawing_types=("sld",),
            entities=(),
            schema_version=3,
            document_metadata=_metadata(),
        )

    with pytest.raises(ValueError, match="duplicate sheet_id"):
        _plan((_sheet("same", 1, "01"), _sheet("SAME", 2, "02")))

    with pytest.raises(ValueError, match="duplicate sheet_number"):
        _plan((_sheet("one", 1, "01"), _sheet("two", 2, "01")))


def test_drawing_level_summary_must_match_primary_sheet():
    import pytest

    with pytest.raises(ValueError, match="must describe the primary sheet"):
        _plan((_sheet("sheet-001", 1, "01", scale="1:5"),))


def test_drawing_plan_factory_builds_schema_three_from_detached_snapshot():
    snapshot = ApplicationDrawingSnapshot(
        project_id="project-001",
        export_id="factory-export",
        source_revision="revision-7",
        source_kind="detached_test_snapshot",
        source_id="snapshot-001",
        symbol_profile=SymbolProfile.ANSI_IEEE,
        drawing_types=("sld",),
        entities=(),
    )

    plan = DrawingPlanFactory.from_snapshot(
        snapshot,
        document_metadata=_metadata(),
        sheets=(_sheet("one", 1, "01"), _sheet("two", 2, "02")),
    )

    assert plan.schema_version == 3
    assert len(plan.sheets) == 2
    assert plan.document_metadata == _metadata()


def test_drawing_plan_factory_builds_schema_four_with_complete_sheet_extents():
    snapshot = ApplicationDrawingSnapshot(
        project_id="project-001",
        export_id="factory-v4-export",
        source_revision="revision-8",
        source_kind="detached_test_snapshot",
        source_id="snapshot-002",
        symbol_profile=SymbolProfile.ANSI_IEEE,
        drawing_types=("sld",),
        entities=(),
    )
    sheets = (
        _sheet(
            "one", 1, "01", height=506.0,
            model_extents=(-400.0, -200.0, 400.0, 200.0),
        ),
        _sheet(
            "two", 2, "02", center=(500.0, 0.0), height=506.0,
            model_extents=(100.0, -200.0, 900.0, 200.0),
        ),
    )

    plan = DrawingPlanFactory.from_snapshot(
        snapshot, document_metadata=_metadata(), sheets=sheets
    )

    assert plan.schema_version == 4
    manifest = ODAFileConverterBackend._build_export_manifest(
        plan,
        SimpleNamespace(schema_version=1, catalogue_version="test-1", fingerprint="a" * 64),
        "ACAD2018",
    )
    assert manifest["manifest_schema_version"] == 2
    assert manifest["sheets"][0]["orientation"] == "landscape"
    assert manifest["sheets"][1]["model_extents"] == [100.0, -200.0, 900.0, 200.0]


def test_drawing_plan_factory_rejects_partial_schema_four_extents():
    import pytest

    snapshot = ApplicationDrawingSnapshot(
        project_id="project-001",
        export_id="factory-mixed-export",
        source_revision="revision-8",
        source_kind="detached_test_snapshot",
        source_id="snapshot-003",
        symbol_profile=SymbolProfile.ANSI_IEEE,
        drawing_types=("sld",),
        entities=(),
    )
    with pytest.raises(ValueError, match="model_extents on every sheet"):
        DrawingPlanFactory.from_snapshot(
            snapshot,
            document_metadata=_metadata(),
            sheets=(
                _sheet("one", 1, "01", height=506.0, model_extents=(-400, -200, 400, 200)),
                _sheet("two", 2, "02", height=506.0),
            ),
        )


def test_revision_comparison_reports_sheet_layout_changes():
    before = _plan((_sheet("sheet-001", 1, "01"),))
    after = _plan((_sheet("sheet-001", 1, "01", center=(250.0, 0.0)),), revision="R1")

    diff = compare_drawing_plans(before, after)

    assert diff.has_changes
    assert any(change.field_name == "sheets" for change in diff.field_changes)


class _FakeText:
    def __init__(self, value: str):
        self.value = value
        self.placement = None

    def set_placement(self, point):
        self.placement = point


class _FakeLayout:
    def __init__(self, name: str):
        self.name = name
        self.lines = []
        self.texts = []
        self.viewports = []
        self.page = None

    def add_line(self, start, end, *, dxfattribs):
        self.lines.append((start, end, dxfattribs))

    def add_text(self, value, *, dxfattribs):
        item = _FakeText(value)
        self.texts.append((item, dxfattribs))
        return item

    def page_setup(self, *, size, margins):
        self.page = (size, margins)

    def add_viewport(self, **kwargs):
        self.viewports.append(kwargs)


class _FakeLayers:
    def __init__(self):
        self.values = {}

    def __contains__(self, name):
        return name in self.values

    def new(self, name, *, dxfattribs):
        self.values[name] = dxfattribs


class _FakeLayouts:
    def __init__(self):
        self.values = {}

    def __contains__(self, name):
        return name in self.values

    def new(self, name):
        layout = _FakeLayout(name)
        self.values[name] = layout
        return layout


class _FakeDocument:
    def __init__(self):
        self.layers = _FakeLayers()
        self.layouts = _FakeLayouts()


def test_oda_backend_creates_one_layout_viewport_and_title_block_per_sheet():
    document = _FakeDocument()
    sheets = (
        _sheet("sheet-001", 1, "01", center=(0.0, 0.0), height=1200.0, scale="NTS"),
        _sheet("sheet-002", 2, "02", center=(800.0, 0.0), height=600.0, scale="NTS"),
    )

    ODAFileConverterBackend._add_drawing_title_block(document, _metadata(), sheets)

    assert set(document.layouts.values) == {
        "GRIDFORGE_SHEET_001",
        "GRIDFORGE_SHEET_002",
    }
    first = document.layouts.values["GRIDFORGE_SHEET_001"]
    second = document.layouts.values["GRIDFORGE_SHEET_002"]
    assert first.page == ((841.0, 594.0), (0, 0, 0, 0))
    assert len(first.viewports) == len(second.viewports) == 1
    assert first.viewports[0]["view_center_point"] == (0.0, 0.0)
    assert first.viewports[0]["view_height"] == 1200.0
    assert second.viewports[0]["view_center_point"] == (800.0, 0.0)
    assert any(item.value == "Sheet 02" for item, _attrs in second.texts)


def test_schema_v4_serializes_explicit_orientation_and_model_extents():
    sheet = _sheet(
        "sheet-001", 1, "01",
        height=506.0,
        orientation="LANDSCAPE",
        model_extents=(-400.0, -200.0, 400.0, 200.0),
    )

    plan = _plan((sheet,))
    payload = drawing_plan_to_dict(plan)

    assert plan.schema_version == 4
    assert payload["sheets"][0]["orientation"] == "landscape"
    assert payload["sheets"][0]["model_extents"] == [-400.0, -200.0, 400.0, 200.0]


def test_schema_v4_rejects_horizontal_model_extents_outside_viewport():
    import pytest

    with pytest.raises(ValueError, match="do not fit"):
        _plan((
            _sheet(
                "sheet-wide", 1, "01",
                height=506.0,
                model_extents=(-420.0, -200.0, 420.0, 200.0),
            ),
        ))


def test_schema_v4_uses_portrait_page_dimensions_for_viewport_fit():
    document = _FakeDocument()
    sheet = _sheet(
        "sheet-portrait", 1, "P01",
        height=753.0,
        orientation="portrait",
        model_extents=(-250.0, -300.0, 250.0, 300.0),
    )
    plan = _plan((sheet,))

    ODAFileConverterBackend._add_drawing_title_block(document, _metadata(), plan.sheets)

    layout = document.layouts.values["GRIDFORGE_SHEET_001"]
    assert plan.schema_version == 4
    assert layout.page == ((594.0, 841.0), (0, 0, 0, 0))
    assert layout.viewports[0]["size"] == (574.0, 753.0)
    assert layout.viewports[0]["center"] == (297.0, 454.5)
    assert layout.viewports[0]["view_height"] == 753.0


def test_schema_v4_rejects_invalid_orientation_and_model_extents():
    import pytest

    with pytest.raises(ValueError, match="orientation"):
        _sheet("bad-orientation", 1, "01", orientation="diagonal")

    with pytest.raises(ValueError, match="positive width and height"):
        _sheet(
            "bad-extents", 1, "01",
            model_extents=(10.0, 0.0, 5.0, 10.0),
        )


def test_schema_v4_requires_world_millimetre_extents():
    import pytest

    from plugins.dwg_export.validation import DrawingPlanValidationError, validate_drawing_plan

    plan = DrawingPlan(
        project_id="project-001",
        export_id="inch-plan",
        source_revision="R0",
        symbol_profile=SymbolProfile.IEC_60617,
        drawing_types=("sld",),
        entities=(),
        units="inch",
        schema_version=4,
        document_metadata=_metadata(),
        sheets=(
            _sheet(
                "sheet-001", 1, "01",
                height=506.0,
                model_extents=(-400.0, -200.0, 400.0, 200.0),
            ),
        ),
    )
    with pytest.raises(DrawingPlanValidationError, match="world coordinates in millimetres"):
        validate_drawing_plan(plan)
