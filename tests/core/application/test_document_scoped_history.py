from __future__ import annotations

from uuid import uuid4

from core.application.command import Command
from core.application.history import CommandHistory


def _record(
    history: CommandHistory,
    name: str,
    *,
    scope_key: str,
    scope_kind: str = "document",
    project_id: str = "project-1",
    activation_generation: int = 1,
    document_id: str | None = None,
):
    command = Command(
        command_type=f"test.{name}",
        payload={"document_id": document_id} if document_id else {},
        command_id=uuid4(),
    )
    return history.record(
        command,
        description=name,
        undo_operations=(lambda: None,),
        scope_key=scope_key,
        scope_kind=scope_kind,
        project_id=project_id,
        activation_generation=activation_generation,
        document_id=document_id,
    )


def _move_latest_to_redo(history: CommandHistory, scope_key: str):
    record = history.pop_undo(scope_key=scope_key)
    assert record is not None
    history.move_undo_to_redo(record)
    return record


def test_interleaved_document_histories_are_independently_ordered():
    history = CommandHistory()
    a1 = _record(history, "a1", scope_key="document:p:1:A", document_id="A")
    b1 = _record(history, "b1", scope_key="document:p:1:B", document_id="B")
    a2 = _record(history, "a2", scope_key="document:p:1:A", document_id="A")

    assert history.peek_undo("document:p:1:A") is a2
    assert history.peek_undo("document:p:1:B") is b1

    assert history.pop_undo("document:p:1:A") is a2
    assert history.peek_undo("document:p:1:A") is a1
    assert history.peek_undo("document:p:1:B") is b1


def test_switching_documents_preserves_each_documents_redo():
    history = CommandHistory()
    a1 = _record(history, "a1", scope_key="document:p:1:A", document_id="A")
    b1 = _record(history, "b1", scope_key="document:p:1:B", document_id="B")

    _move_latest_to_redo(history, "document:p:1:A")
    _move_latest_to_redo(history, "document:p:1:B")

    assert history.peek_redo("document:p:1:A") is a1
    assert history.peek_redo("document:p:1:B") is b1


def test_new_document_edit_invalidates_only_that_documents_redo():
    history = CommandHistory()
    a1 = _record(history, "a1", scope_key="document:p:1:A", document_id="A")
    b1 = _record(history, "b1", scope_key="document:p:1:B", document_id="B")
    _move_latest_to_redo(history, "document:p:1:A")
    _move_latest_to_redo(history, "document:p:1:B")

    a2 = _record(history, "a2", scope_key="document:p:1:A", document_id="A")

    assert history.peek_redo("document:p:1:A") is None
    assert history.peek_redo("document:p:1:B") is b1
    assert history.peek_undo("document:p:1:A") is a2
    assert a1 not in history.redo_commands()


def test_project_mutation_invalidates_redo_for_same_activation_only():
    history = CommandHistory()
    a = _record(history, "a", scope_key="document:p:4:A", document_id="A",
                project_id="p", activation_generation=4)
    b = _record(history, "b", scope_key="document:p:4:B", document_id="B",
                project_id="p", activation_generation=4)
    other = _record(history, "other", scope_key="document:q:4:C", document_id="C",
                    project_id="q", activation_generation=4)
    _move_latest_to_redo(history, "document:p:4:A")
    _move_latest_to_redo(history, "document:p:4:B")
    _move_latest_to_redo(history, "document:q:4:C")

    _record(history, "core", scope_key="project:p:4", scope_kind="project",
            project_id="p", activation_generation=4)

    assert history.peek_redo("document:p:4:A") is None
    assert history.peek_redo("document:p:4:B") is None
    assert history.peek_redo("document:q:4:C") is other


def test_closing_document_purges_undo_redo_records_and_inverse_references():
    history = CommandHistory()
    a = _record(history, "a", scope_key="document:p:1:A", document_id="A")
    b = _record(history, "b", scope_key="document:p:1:B", document_id="B")
    _move_latest_to_redo(history, "document:p:1:A")

    history.purge_scope("document:p:1:A")

    assert history.undo_commands("document:p:1:A") == ()
    assert history.redo_commands("document:p:1:A") == ()
    assert history.peek_undo("document:p:1:B") is b
    assert a not in history.undo_commands()
    assert a not in history.redo_commands()


def test_project_replacement_uses_a_distinct_activation_scope():
    history = CommandHistory()
    old = _record(history, "old", scope_key="document:p:1:A", document_id="A",
                  project_id="p", activation_generation=1)
    new = _record(history, "new", scope_key="document:p:2:A", document_id="A",
                  project_id="p", activation_generation=2)

    assert history.peek_undo("document:p:1:A") is old
    assert history.peek_undo("document:p:2:A") is new
