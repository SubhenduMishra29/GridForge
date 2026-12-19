"""Trusted append-only audit sink contract for Protection operator authorizations.

The implementation is supplied by the deployment's durable audit backend.
This protocol does not claim durability or tamper resistance by itself.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import sqlite3
from threading import RLock
from typing import Any, Protocol


class ProtectionOperatorAuthorizationAuditSink(Protocol):
    """Deployment-owned sink for authorization issuance evidence."""

    def append_authorization_record(self, record: Mapping[str, Any]) -> None:
        """Durably append one idempotent, immutable authorization audit record.

        Implementations must reject conflicting reuse of authorization_id and
        preserve the supplied payload digest and record identity.
        """
        ...


@dataclass(frozen=True, slots=True)
class ProtectionOperatorAuthorizationAuditStore:
    """SQLite-backed append-only sink for signed Protection authorization evidence.

    The database path is deployment-owned. Integrity is hash-chained within
    this database; operators must still protect the database and its backups.
    """

    database_path: str

    def __post_init__(self) -> None:
        if not isinstance(self.database_path, str) or not self.database_path.strip():
            raise ValueError("database_path must be a non-empty string.")
        object.__setattr__(self, "_lock", RLock())

    @staticmethod
    def _canonical(value: Any) -> str:
        def plain(item: Any) -> Any:
            if isinstance(item, Mapping):
                return {str(key): plain(value) for key, value in item.items()}
            if isinstance(item, (tuple, list)):
                return [plain(value) for value in item]
            if item is None or isinstance(item, (str, int, bool)):
                return item
            if isinstance(item, float) and math.isfinite(item):
                return item
            raise TypeError("Authorization audit records must contain finite JSON values only.")
        return json.dumps(plain(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)

    def _connect(self) -> sqlite3.Connection:
        path = Path(self.database_path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, timeout=2.0)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("PRAGMA busy_timeout=2000")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS protection_operator_authorization_audit ("
            "sequence INTEGER PRIMARY KEY AUTOINCREMENT, authorization_id TEXT NOT NULL UNIQUE, "
            "signed_payload_digest TEXT NOT NULL, record_json TEXT NOT NULL, "
            "previous_hash TEXT NOT NULL, record_hash TEXT NOT NULL)"
        )
        connection.execute(
            "CREATE TRIGGER IF NOT EXISTS protection_operator_audit_no_update "
            "BEFORE UPDATE ON protection_operator_authorization_audit "
            "BEGIN SELECT RAISE(ABORT, 'Protection operator audit records are append-only'); END"
        )
        connection.execute(
            "CREATE TRIGGER IF NOT EXISTS protection_operator_audit_no_delete "
            "BEFORE DELETE ON protection_operator_authorization_audit "
            "BEGIN SELECT RAISE(ABORT, 'Protection operator audit records are append-only'); END"
        )
        return connection

    def append_authorization_record(self, record: Mapping[str, Any]) -> None:
        if not isinstance(record, Mapping):
            raise TypeError("record must be a mapping.")
        authorization_id = record.get("authorization_id")
        payload_digest = record.get("signed_payload_digest")
        payload = record.get("signed_payload")
        if not isinstance(authorization_id, str) or not authorization_id.strip():
            raise ValueError("authorization_id is required.")
        if not isinstance(payload_digest, str) or len(payload_digest) != 64:
            raise ValueError("signed_payload_digest must be a SHA-256 digest.")
        canonical_payload = self._canonical(payload)
        actual_digest = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()
        if actual_digest != payload_digest:
            raise ValueError("Authorization audit payload digest does not match the signed payload.")
        record_json = self._canonical(record)
        with self._lock:
            connection = self._connect()
            try:
                connection.execute("BEGIN IMMEDIATE")
                existing = connection.execute(
                    "SELECT record_json FROM protection_operator_authorization_audit WHERE authorization_id=?",
                    (authorization_id,),
                ).fetchone()
                if existing is not None:
                    if existing[0] != record_json:
                        raise ValueError("Conflicting reuse of Protection authorization_id is rejected.")
                    connection.commit()
                    return
                prior = connection.execute(
                    "SELECT record_hash FROM protection_operator_authorization_audit ORDER BY sequence DESC LIMIT 1"
                ).fetchone()
                previous_hash = prior[0] if prior else "GENESIS"
                sequence = connection.execute(
                    "SELECT COALESCE(MAX(sequence), 0) + 1 FROM protection_operator_authorization_audit"
                ).fetchone()[0]
                hash_input = self._canonical({
                    "sequence": sequence,
                    "authorization_id": authorization_id,
                    "signed_payload_digest": payload_digest,
                    "record_json": record_json,
                    "previous_hash": previous_hash,
                })
                record_hash = hashlib.sha256(hash_input.encode("utf-8")).hexdigest()
                connection.execute(
                    "INSERT INTO protection_operator_authorization_audit "
                    "(sequence, authorization_id, signed_payload_digest, record_json, previous_hash, record_hash) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (sequence, authorization_id, payload_digest, record_json, previous_hash, record_hash),
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
            finally:
                connection.close()
