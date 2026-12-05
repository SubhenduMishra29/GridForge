from pathlib import Path

import pytest

from ui.panels.instrumentation_wiring_schedule_export_panel import (
    _write_new_documents,
)


def _documents():
    return {
        "cable_schedule.csv": "project_id,activation_generation,cable_id\nP1,1,C1\n",
        "schedule_export_report.csv": (
            "project_id,activation_generation,schedule,row_count,incomplete_row_count,incomplete_reasons\n"
            "P1,1,cable_schedule.csv,1,0,[]\n"
        ),
    }


def test_export_writes_all_documents_without_overwriting(tmp_path: Path):
    written = _write_new_documents(_documents(), tmp_path)

    assert written == ("cable_schedule.csv", "schedule_export_report.csv")
    assert (tmp_path / "cable_schedule.csv").read_text(encoding="utf-8").endswith("P1,1,C1\n")
    assert (tmp_path / "schedule_export_report.csv").exists()
    assert not list(tmp_path.glob(".gridforge-*.tmp"))


def test_export_refuses_existing_file_before_publishing_any_document(tmp_path: Path):
    existing = tmp_path / "cable_schedule.csv"
    existing.write_text("keep-existing\n", encoding="utf-8")

    with pytest.raises(FileExistsError, match="not overwritten"):
        _write_new_documents(_documents(), tmp_path)

    assert existing.read_text(encoding="utf-8") == "keep-existing\n"
    assert not (tmp_path / "schedule_export_report.csv").exists()


def test_export_rejects_missing_completeness_report(tmp_path: Path):
    documents = {"cable_schedule.csv": "project_id,activation_generation,cable_id\n"}

    with pytest.raises(ValueError, match="completeness report is missing"):
        _write_new_documents(documents, tmp_path)


def test_export_rolls_back_published_files_when_publication_fails(tmp_path: Path, monkeypatch):
    import ui.panels.instrumentation_wiring_schedule_export_panel as export_panel

    original_link = export_panel.os.link
    calls = 0

    def fail_second_link(source, target):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("simulated publication failure")
        return original_link(source, target)

    monkeypatch.setattr(export_panel.os, "link", fail_second_link)
    with pytest.raises(OSError, match="simulated publication failure"):
        _write_new_documents(_documents(), tmp_path)

    assert not (tmp_path / "cable_schedule.csv").exists()
    assert not (tmp_path / "schedule_export_report.csv").exists()
    assert not list(tmp_path.glob(".gridforge-*.tmp"))


@pytest.mark.parametrize(
    "unsafe_name",
    [
        "../escape.csv",
        "subdir" + chr(92) + "escape.csv",
        "C:escape.csv",
        "bad" + chr(0) + "name.csv",
    ],
)
def test_export_rejects_path_traversal_and_platform_specific_names(tmp_path: Path, unsafe_name: str):
    documents = _documents()
    documents[unsafe_name] = chr(10).join(("project_id,activation_generation", "P1,1", ""))

    with pytest.raises(ValueError, match="Unsafe schedule export filename"):
        _write_new_documents(documents, tmp_path)

    assert list(tmp_path.iterdir()) == []


def test_export_rejects_case_insensitive_filename_collisions(tmp_path: Path):
    documents = _documents()
    documents["CABLE_SCHEDULE.csv"] = chr(10).join(("project_id,activation_generation", "P1,1", ""))

    with pytest.raises(ValueError, match="duplicate schedule export filename"):
        _write_new_documents(documents, tmp_path)
