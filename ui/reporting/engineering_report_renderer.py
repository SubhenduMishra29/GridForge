"""Paginated, provenance-preserving print/PDF rendering for immutable engineering reports.

This module is a UI presentation adapter. It accepts detached report document or
package mappings and never calculates, edits, or republishes engineering evidence.
"""
from __future__ import annotations

from collections.abc import Mapping
import html
import json
import math
from pathlib import Path
from typing import Any

from ui.core.qt import (
    QDialog,
    QMarginsF,
    QPageLayout,
    QPageSize,
    QPdfWriter,
    QPrintDialog,
    QPrinter,
    QTextDocument,
    QFont,
)


def _plain(value: Any) -> Any:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Report rendering rejects non-finite numeric evidence.")
        return value
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        return _plain(to_dict())
    raise TypeError(f"Unsupported report rendering value: {type(value).__name__}.")


def _format_scalar(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        return format(value, ".12g")
    return str(value)


def _value_html(value: Any, depth: int = 0) -> str:
    if isinstance(value, Mapping):
        if depth >= 4:
            return "<pre>" + html.escape(json.dumps(_plain(value), ensure_ascii=False, sort_keys=True, indent=2)) + "</pre>"
        rows = []
        for key in sorted(value, key=lambda item: str(item)):
            rows.append(
                "<tr><th>" + html.escape(str(key)) + "</th><td>"
                + _value_html(value[key], depth + 1) + "</td></tr>"
            )
        return "<table class='nested'><tbody>" + "".join(rows) + "</tbody></table>"
    if isinstance(value, (tuple, list)):
        if not value:
            return "<span class='muted'>None recorded</span>"
        return "<ol>" + "".join("<li>" + _value_html(item, depth + 1) + "</li>" for item in value) + "</ol>"
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Report rendering rejects non-finite numeric evidence.")
    return html.escape(_format_scalar(value))


def _document_html(document: Mapping[str, Any], index: int | None = None) -> str:
    title = html.escape(str(document.get("title") or "Engineering report"))
    heading = f"<h1>{index}. {title}</h1>" if index is not None else f"<h1>{title}</h1>"
    metadata = {
        "Discipline": document.get("discipline"),
        "Project": document.get("project_id"),
        "Activation generation": document.get("activation_generation"),
        "Source identity": document.get("source_identity"),
        "Schema": f"{document.get('schema', 'unavailable')} / {document.get('schema_version', 'unavailable')}",
        "Source revision": document.get("source_revision"),
    }
    parts = [heading, _value_html(metadata)]
    sections = document.get("sections", ())
    if not isinstance(sections, (tuple, list)):
        raise ValueError("Engineering report sections must be an array.")
    for section in sections:
        if not isinstance(section, Mapping):
            raise ValueError("Engineering report section must be an object.")
        section_title = html.escape(str(section.get("title") or section.get("section_id") or "Report section"))
        status = html.escape(str(section.get("status") or "unavailable").upper())
        parts.append(f"<h2>{section_title} <span class='status'>[{status}]</span></h2>")
        diagnostics = section.get("diagnostics", ())
        if diagnostics:
            parts.append("<h3>Diagnostics</h3><ul>" + "".join(
                "<li>" + html.escape(str(item)) + "</li>" for item in diagnostics
            ) + "</ul>")
        records = section.get("records", ())
        if not isinstance(records, (tuple, list)):
            raise ValueError("Engineering report section records must be an array.")
        if not records:
            parts.append("<p class='muted'>No records in this section.</p>")
            continue
        for record_index, record in enumerate(records, start=1):
            parts.append(f"<h3>Record {record_index}</h3>")
            parts.append(_value_html(record))
    return "".join(parts)


def render_engineering_report_html(payload: Mapping[str, Any]) -> str:
    """Create escaped HTML from one immutable report or validated package payload."""
    snapshot = _plain(payload)
    if not isinstance(snapshot, Mapping):
        raise TypeError("Report payload must be a mapping.")
    schema = snapshot.get("schema")
    if schema == "gridforge.engineering-report":
        body = _document_html(snapshot)
        title = str(snapshot.get("title") or "Engineering Report")
        provenance = f"Project {snapshot.get('project_id', 'unavailable')} · Activation {snapshot.get('activation_generation', 'unavailable')}"
    elif schema == "gridforge.engineering-report-package":
        title = str(snapshot.get("title") or "Engineering Evidence Package")
        coverage = snapshot.get("coverage", {})
        provenance = f"Project {snapshot.get('project_id', 'unavailable')} · Activation {snapshot.get('activation_generation', 'unavailable')}"
        parts = [
            "<h1>" + html.escape(title) + "</h1>",
            "<h2>Package coverage and compatibility</h2>",
            _value_html(coverage),
            _value_html(snapshot.get("compatibility", {})),
            "<h2>Evidence lineage</h2>",
            _value_html(snapshot.get("lineage", {})),
        ]
        documents = snapshot.get("documents", ())
        if not isinstance(documents, (tuple, list)) or not documents:
            raise ValueError("Engineering report package contains no documents.")
        for index, document in enumerate(documents, start=1):
            if not isinstance(document, Mapping):
                raise ValueError("Engineering report package document is invalid.")
            parts.append("<div class='report-document'>" + _document_html(document, index) + "</div>")
        body = "".join(parts)
    else:
        raise ValueError("Unsupported engineering report or package schema.")
    style = """
    <style>
      body { font-family: Arial, sans-serif; font-size: 9pt; color: #17212b; }
      h1 { font-size: 19pt; color: #17365d; margin-bottom: 5pt; }
      h2 { font-size: 13pt; color: #1f4e79; border-bottom: 1px solid #9aa9b8; margin-top: 16pt; }
      h3 { font-size: 10pt; color: #34495e; margin-top: 10pt; }
      p { margin: 4pt 0; }
      table { border-collapse: collapse; width: 100%; }
      th, td { border: 1px solid #b7c1ca; padding: 4pt; vertical-align: top; }
      th { background: #e9eef3; text-align: left; }
      table.nested { margin: 3pt 0; }
      table.nested th { width: 28%; }
      .status { color: #44566a; font-size: 8pt; }
      .muted { color: #65717c; font-style: italic; }
      pre { white-space: pre-wrap; font-family: Consolas, monospace; font-size: 8pt; }
      li { margin: 2pt 0; }
    </style>
    """
    header = (
        "<p class='muted'>GridForge V2 · " + html.escape(provenance)
        + " · Immutable source evidence; no report-side engineering recalculation.</p>"
    )
    return "<html><head>" + style + "</head><body>" + header + body + "</body></html>"


def _document_for(payload: Mapping[str, Any]) -> QTextDocument:
    document = QTextDocument()
    document.setDefaultFont(QFont("Arial", 9))
    document.setHtml(render_engineering_report_html(payload))
    return document


def export_engineering_report_pdf(payload: Mapping[str, Any], destination: str | Path) -> Path:
    """Render a report/package to multipage A4 PDF at the requested staging path."""
    path = Path(destination)
    if not str(path).strip():
        raise ValueError("PDF destination must be non-empty.")
    document = _document_for(payload)
    writer = QPdfWriter(str(path))
    writer.setResolution(144)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(14, 14, 14, 14), QPageLayout.Unit.Millimeter)
    document.print_(writer)
    return path


def print_engineering_report(payload: Mapping[str, Any], parent: Any = None) -> bool:
    """Open the native print dialog and print the same paginated report projection."""
    document = _document_for(payload)
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    printer.setPageMargins(QMarginsF(14, 14, 14, 14), QPageLayout.Unit.Millimeter)
    dialog = QPrintDialog(printer, parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return False
    document.print_(printer)
    return True


__all__ = [
    "render_engineering_report_html",
    "export_engineering_report_pdf",
    "print_engineering_report",
]
