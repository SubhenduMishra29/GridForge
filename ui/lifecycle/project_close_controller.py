# ============================================================
# File: ui/lifecycle/project_close_controller.py
# GridForge V2 — Project Close Decision Boundary
# Author: Subhendu Mishra
# ============================================================

"""Resolve the UI side of dirty-project shutdown before Application close."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from core.application.project_transition import ProjectTransitionDecision, ProjectTransitionRequired


DecisionProvider = Callable[[Any], ProjectTransitionDecision | str]
SaveAsPathProvider = Callable[[Any], str | None]
CloseFailureHandler = Callable[[str, Exception], None]
_logger = logging.getLogger(__name__)


class ProjectCloseController:
    """Bridge the window-close request to the Application transition contract."""

    def __init__(
        self,
        *,
        application: Any,
        decision_provider: DecisionProvider,
        save_as_path_provider: SaveAsPathProvider | None = None,
        failure_handler: CloseFailureHandler | None = None,
    ) -> None:
        if application is None:
            raise TypeError("application is required.")
        if not callable(decision_provider):
            raise TypeError("decision_provider must be callable.")
        if save_as_path_provider is not None and not callable(save_as_path_provider):
            raise TypeError("save_as_path_provider must be callable or None.")
        if failure_handler is not None and not callable(failure_handler):
            raise TypeError("failure_handler must be callable or None.")
        self._application = application
        self._decision_provider = decision_provider
        self._save_as_path_provider = save_as_path_provider
        self._failure_handler = failure_handler

    @property
    def application(self) -> Any:
        return self._application

    def _report_failure(self, operation: str, error: Exception) -> None:
        _logger.exception("Project close failed during %s; keeping the window open.", operation)
        if self._failure_handler is not None:
            try:
                self._failure_handler(operation, error)
            except Exception:
                _logger.exception("Project-close failure handler also failed.")

    def request_close(self) -> bool:
        """Return True only after the complete project-close transition succeeds."""
        application = self._application
        if not bool(application.is_dirty):
            try:
                application.close_project()
                return True
            except Exception as error:
                self._report_failure("closing the active project", error)
                return False

        context = application.project_lifecycle.context
        try:
            decision = self._decision_provider(context)
            normalized = (
                decision
                if isinstance(decision, ProjectTransitionDecision)
                else ProjectTransitionDecision(str(decision).strip().lower())
            )
            if normalized is ProjectTransitionDecision.CANCEL:
                # CANCEL is a completed UI decision, not an exception path.
                return False

            if normalized is ProjectTransitionDecision.SAVE:
                if context is not None and context.path is None:
                    if self._save_as_path_provider is None:
                        return False
                    path = self._save_as_path_provider(context)
                    if not path:
                        # Save As cancellation leaves the outgoing project untouched.
                        return False
                    application.save_project_as(path)
                else:
                    # A workspace-only dirty document also requires a package save;
                    # checking Application.is_dirty alone is insufficient.
                    application.save_project()

            # The successful save above clears both Application and document dirty
            # state. close_project therefore performs no second save.
            application.close_project(decision=normalized)
            return True
        except Exception as error:
            # Any unresolved decision, Save As failure, or close-transition
            # failure must keep the window open and preserve the active project.
            self._report_failure("resolving the project close transition", error)
            return False


__all__ = ["DecisionProvider", "SaveAsPathProvider", "ProjectCloseController"]
