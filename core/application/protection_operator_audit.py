"""Trusted append-only audit sink contract for Protection operator authorizations.

The implementation is supplied by the deployment's durable audit backend.
This protocol does not claim durability or tamper resistance by itself.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol


class ProtectionOperatorAuthorizationAuditSink(Protocol):
    """Deployment-owned sink for authorization issuance evidence."""

    def append_authorization_record(self, record: Mapping[str, Any]) -> None:
        """Durably append one idempotent, immutable authorization audit record.

        Implementations must reject conflicting reuse of authorization_id and
        preserve the supplied payload digest and record identity.
        """
        ...
