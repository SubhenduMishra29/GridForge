from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def _source(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_recovery_artifact_dialog_exposes_explicit_operator_operations() -> None:
    source = _source("ui/dialogs/recovery_artifact_manager.py")
    tree = ast.parse(source)
    class_node = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "RecoveryArtifactManagerDialog"
    )
    methods = {
        node.name for node in class_node.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert {
        "refresh", "inspect_selected", "export_selected", "discard_selected",
        "preview_retention", "apply_retention",
    }.issubset(methods)
    assert "does not apply or replay" in source or "never applies or replays" in source


def test_recovery_artifact_action_is_canonically_routed_and_presented() -> None:
    catalog = _source("ui/core/action_catalog.py")
    menu = _source("ui/plugins/menu_plugin.py")
    main = _source("main.py")
    assert '"help.recovery_artifacts"' in catalog
    assert 'a("help.recovery_artifacts", "Recovery Artifact Evidence…"' in menu
    assert '"help.recovery_artifacts": _open_recovery_artifacts' in main
    assert '"recovery_artifact_store": gridforge_application.recovery_artifact_store' in main


def test_retention_apply_rechecks_preview_before_deleting() -> None:
    source = _source("ui/dialogs/recovery_artifact_manager.py")
    apply_method = source.split("    def apply_retention(self) -> None:", 1)[1]
    assert "current_preview = tuple(self._store.prune(dry_run=True).affected_paths)" in apply_method
    assert "current_preview != self._retention_preview" in apply_method
    assert "self._store.prune(dry_run=False)" in apply_method
