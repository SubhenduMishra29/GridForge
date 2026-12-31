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
    always execute from the dispatcher's Qt owner thread.
    """

    _completion_ready = Signal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._lock = RLock()
        self._accepting = True
        self._closed = False
        self._entries: dict[int, tuple[Any, Any, tuple[str, int, str], Any, Any]] = {}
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
            future.add_done_callback(lambda _completed, completion_key=key: self._post_completion(completion_key))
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
            # The composition shutdown path drains all retained Futures before
            # destroying this QObject; a deleted wrapper is therefore an
            # ownership-contract violation, not a reason to mutate UI here.
            return

    @Slot(object)
    def _deliver_queued(self, key: object) -> None:
        if isinstance(key, int) and not isinstance(key, bool):
            self._deliver(key)

    def _deliver(self, key: int) -> None:
        with self._lock:
            entry = self._entries.pop(key, None)
        if entry is None:
            return
        future, application, scope, weak_presenter, controller = entry
        result = None
        error: BaseException | None = None
        try:
            result = future.result()
        except BaseException as exc:
            error = exc
            try:
                abort = getattr(application, "abort_async_commit", None)
                if callable(abort):
                    abort()
            except BaseException as abort_error:
                error = BaseExceptionGroup(
                    "Async commit failed and its Application guard could not be released.",
                    [exc, abort_error],
                )
        else:
            try:
                application.complete_async_commit(result)
            except BaseException as exc:
                error = exc
                try:
                    abort = getattr(application, "abort_async_commit", None)
                    if callable(abort):
                        abort()
                except BaseException as abort_error:
                    error = BaseExceptionGroup(
                        "Async commit finalization failed and its Application guard could not be released.",
                        [exc, abort_error],
                    )
            else:
                state_changed = getattr(controller, "state_changed", None)
                emit = getattr(state_changed, "emit", None)
                if callable(emit):
                    try:
                        emit()
                    except BaseException:
                        pass
        presenter = weak_presenter()
        if presenter is not None:
            try:
                presenter(future, result, error, scope, application)
            except BaseException:
                # Presentation failure cannot roll back an already-finalized
                # Application command or strand the dispatcher queue.
                pass

    def drain_and_close(self) -> None:
        """Reject new work, wait for every accepted Future, and finalize once."""
        with self._lock:
            if self._closed:
                return
            self._accepting = False
            keys = tuple(self._entries)
        failures: list[BaseException] = []
        for key in keys:
            with self._lock:
                entry = self._entries.get(key)
            if entry is None:
                continue
            future = entry[0]
            try:
                future.result()
            except BaseException:
                # _deliver performs the canonical abort and presentation handoff.
                pass
            try:
                self._deliver(key)
            except BaseException as exc:
                failures.append(exc)
        if failures:
            raise BaseExceptionGroup(
                "One or more async commit completions failed during dispatcher drain.",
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
