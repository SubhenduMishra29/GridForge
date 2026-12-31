# ============================================================
# GridForge V2 — Async Commit Completion Dispatcher
# ============================================================
"""Composition-owned UI-thread finalization for Application async commits."""

from __future__ import annotations

from threading import RLock
from typing import Any, Callable
from weakref import WeakMethod

from ui.core.qt import QObject, Qt, Signal, Slot


class AsyncCommitCompletionDispatcher(QObject):
    """Finalize Application commits independently of any individual panel.

    Future callbacks only enqueue an opaque key through a queued Qt signal.
    Application semantic completion and optional panel presentation therefore
    always execute from the dispatcher's Qt owner thread. Failed guard release
    retains its exact owner entry so shutdown can retry the abort without
    repeating a completion that may already have partially executed.
    """

    _completion_ready = Signal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._lock = RLock()
        self._accepting = True
        self._closed = False
        self._entries: dict[int, tuple[Any, Any, tuple[str, int, str], Any, Any]] = {}
        self._abort_pending: dict[int, BaseException] = {}
        self._delivery_failures: dict[int, BaseException] = {}
        self._completion_ready.connect(
            self._deliver_queued,
            Qt.ConnectionType.QueuedConnection,
        )

    @property
    def pending_count(self) -> int:
        with self._lock:
            return len(self._entries)

    @property
    def accepting(self) -> bool:
        with self._lock:
            return self._accepting and not self._closed

    def register(
        self,
        *,
        future: Any,
        application: Any,
        scope: tuple[str, int, str],
        presenter: Callable[..., Any],
        controller: Any | None = None,
    ) -> None:
        """Retain completion authority, but only a weak reference to the view."""
        if not callable(getattr(future, "add_done_callback", None)):
            raise TypeError("future must support add_done_callback().")
        if not callable(getattr(application, "complete_async_commit", None)):
            raise TypeError("application must expose complete_async_commit().")
        if not callable(getattr(application, "abort_async_commit", None)):
            raise TypeError("application must expose abort_async_commit().")
        if (
            not isinstance(scope, tuple)
            or len(scope) != 3
            or not isinstance(scope[0], str)
            or not scope[0].strip()
            or isinstance(scope[1], bool)
            or not isinstance(scope[1], int)
            or scope[1] < 1
            or not isinstance(scope[2], str)
            or not scope[2].strip()
        ):
            raise ValueError("scope must contain project ID, activation generation and document ID.")
        try:
            weak_presenter = WeakMethod(presenter)
        except TypeError as exc:
            raise TypeError("presenter must be a bound method so the dispatcher cannot retain its widget.") from exc
        key = id(future)
        with self._lock:
            if not self._accepting or self._closed:
                raise RuntimeError("Async commit completion dispatcher is closing or closed.")
            if key in self._entries:
                raise RuntimeError("This Future is already registered for async commit completion.")
            self._entries[key] = (future, application, scope, weak_presenter, controller)
        try:
            future.add_done_callback(
                lambda _completed, completion_key=key: self._post_completion(completion_key)
            )
        except BaseException:
            with self._lock:
                self._entries.pop(key, None)
            raise

    def _post_completion(self, key: int) -> None:
        with self._lock:
            if self._closed or key not in self._entries:
                return
        try:
            self._completion_ready.emit(key)
        except RuntimeError:
            # Shutdown retains the entry and retries finalization before the
            # Application executor is released; worker callbacks never mutate UI.
            return

    @Slot(object)
    def _deliver_queued(self, key: object) -> None:
        if isinstance(key, int) and not isinstance(key, bool):
            # Do not let a failed Application guard release escape a Qt slot.
            # The retained failure is surfaced by drain_and_close().
            self._deliver(key)

    def _deliver(self, key: int) -> None:
        with self._lock:
            entry = self._entries.get(key)
            abort_error = self._abort_pending.get(key)
        if entry is None:
            return

        future, application, scope, weak_presenter, controller = entry
        result = None
        error: BaseException | None = None
        finalized = False

        if abort_error is not None:
            # Completion already failed and abort previously failed. Never call
            # complete_async_commit() a second time: retry only guard release.
            try:
                application.abort_async_commit()
            except BaseException as retry_error:
                failure = BaseExceptionGroup(
                    "Async commit completion failed and its Application guard remains owned.",
                    [abort_error, retry_error],
                )
                with self._lock:
                    self._delivery_failures[key] = failure
                return
            error = abort_error
            finalized = True
        else:
            try:
                result = future.result()
            except BaseException as worker_error:
                error = worker_error
                try:
                    application.abort_async_commit()
                except BaseException as abort_error:
                    failure = BaseExceptionGroup(
                        "Async commit worker failed and its Application guard could not be released.",
                        [worker_error, abort_error],
                    )
                    with self._lock:
                        self._abort_pending[key] = worker_error
                        self._delivery_failures[key] = failure
                    return
                finalized = True
            else:
                try:
                    application.complete_async_commit(result)
                except BaseException as completion_error:
                    error = completion_error
                    try:
                        application.abort_async_commit()
                    except BaseException as abort_error:
                        failure = BaseExceptionGroup(
                            "Async commit finalization failed and its Application guard could not be released.",
                            [completion_error, abort_error],
                        )
                        with self._lock:
                            self._abort_pending[key] = completion_error
                            self._delivery_failures[key] = failure
                        return
                    finalized = True
                else:
                    finalized = True
                    state_changed = getattr(controller, "state_changed", None)
                    emit = getattr(state_changed, "emit", None)
                    if callable(emit):
                        try:
                            emit()
                        except BaseException:
                            pass

        if not finalized:
            return
        with self._lock:
            self._entries.pop(key, None)
            self._abort_pending.pop(key, None)
            self._delivery_failures.pop(key, None)

        presenter = weak_presenter()
        if presenter is not None:
            try:
                presenter(future, result, error, scope, application)
            except BaseException:
                # Presentation failure cannot roll back an already-finalized
                # Application command or strand the dispatcher queue.
                pass

    def drain_and_close(self) -> None:
        """Reject new work, drain accepted Futures and retain failed guard release for retry."""
        with self._lock:
            if self._closed:
                return
            self._accepting = False
            keys = tuple(self._entries)

        for key in keys:
            with self._lock:
                entry = self._entries.get(key)
            if entry is None:
                continue
            future = entry[0]
            try:
                future.result()
            except BaseException:
                # _deliver owns the canonical abort and error presentation.
                pass
            self._deliver(key)

        with self._lock:
            failures = [
                self._delivery_failures.get(key)
                for key in self._entries
                if self._delivery_failures.get(key) is not None
            ]
            pending = tuple(self._entries)
        if pending:
            if not failures:
                failures = [
                    RuntimeError(f"Async commit completion {key} remains owned after drain.")
                    for key in pending
                ]
            raise BaseExceptionGroup(
                "Async commit dispatcher cannot close while Application completion guards remain owned.",
                failures,
            )

        try:
            self._completion_ready.disconnect(self._deliver_queued)
        except (RuntimeError, TypeError):
            pass
        with self._lock:
            if self._entries:
                raise RuntimeError("Async commit dispatcher still owns pending completions after drain.")
            self._closed = True

    def close(self) -> None:
        self.drain_and_close()


__all__ = ["AsyncCommitCompletionDispatcher"]
