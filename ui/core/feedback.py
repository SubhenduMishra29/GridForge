"""Shared UI-only helpers for concise operation feedback."""

from __future__ import annotations

from typing import Any


def present_operation_failure(
    widget: Any,
    summary: str,
    error: BaseException,
) -> None:
    """Present a concise user-facing failure and retain technical detail in a tooltip.

    The owning workspace remains responsible for durable engineering diagnostics
    and recovery/navigation. This helper only standardizes the local presentation.
    """
    if widget is None or not callable(getattr(widget, "setText", None)):
        raise TypeError("widget must expose setText().")
    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("summary must be a non-empty string.")
    if not isinstance(error, BaseException):
        raise TypeError("error must be an exception.")
    widget.setText(summary.strip())
    set_tooltip = getattr(widget, "setToolTip", None)
    if callable(set_tooltip):
        set_tooltip(f"{type(error).__name__}: {error}")


__all__ = ["present_operation_failure"]
