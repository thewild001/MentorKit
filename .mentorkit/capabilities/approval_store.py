"""Tamper-evident local ODD approval-event ledger.

The hash chain detects accidental corruption and partial edits. It is not a
security boundary against a compromised same-user account.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
import uuid
from typing import Any, Mapping


_ZERO_HASH = "0" * 64


@dataclass(frozen=True, slots=True)
class ApprovalEventReceipt:
    event_id: str
    sequence: int
    event_hash: str
    created_at: int


def _canonical(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


class SQLiteODDApprovalEventStore:
    """Append-only, hash-chained ODD approval decisions in the broker state DB."""

    SCHEMA_VERSION = 1

    def __init__(self, database: str | Path):
        path = Path(database).expanduser()
        if not str(path).strip() or str(path) == ":memory:":
            raise ValueError("an explicit durable approval database path is required")
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if path.is_symlink():
            raise ValueError("approval database cannot be a symlink")
        if os.name != "nt":
            os.chmod(path.parent, 0o700)
        self._db = sqlite3.connect(str(path), timeout=5, isolation_level=None)
        try:
            if os.name != "nt":
                os.chmod(path, 0o600)
            self._db.execute("PRAGMA busy_timeout = 5000")
            self._db.execute("PRAGMA foreign_keys = ON")
            version = self._db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, self.SCHEMA_VERSION):
                raise RuntimeError("unsupported ODD approval-event schema version")
            self._db.execute("""
                CREATE TABLE IF NOT EXISTS odd_approval_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    request_id TEXT NOT NULL UNIQUE,
                    payload TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL UNIQUE,
                    created_at INTEGER NOT NULL,
                    schema_version INTEGER NOT NULL CHECK (schema_version = 1)
                )
            """)
            self._db.execute(f"PRAGMA user_version = {self.SCHEMA_VERSION}")
        except Exception:
            self._db.close()
            raise

    def close(self) -> None:
        self._db.close()

    def append(self, payload: Mapping[str, Any]) -> ApprovalEventReceipt:
        if not isinstance(payload, Mapping):
            raise ValueError("approval event payload must be a mapping")
        body = dict(payload)
        if body.get("schema_version") != self.SCHEMA_VERSION:
            raise ValueError("unsupported approval event schema")
        request_id = body.get("request_id")
        if not isinstance(request_id, str) or not request_id.strip():
            raise ValueError("approval event request_id is required")
        created_at = body.get("created_at")
        if isinstance(created_at, bool) or not isinstance(created_at, int) or created_at <= 0:
            raise ValueError("approval event created_at must be a positive timestamp")
        event_id = uuid.uuid4().hex
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                self.verify_chain()
                row = self._db.execute(
                    "SELECT event_hash FROM odd_approval_events ORDER BY sequence DESC LIMIT 1"
                ).fetchone()
                previous_hash = row[0] if row else _ZERO_HASH
                sequence = int(self._db.execute(
                    "SELECT COALESCE(MAX(sequence), 0) + 1 FROM odd_approval_events"
                ).fetchone()[0])
                body["event_id"] = event_id
                body["sequence"] = sequence
                encoded = _canonical(body)
                event_hash = hashlib.sha256(
                    (previous_hash + "\n" + encoded).encode("utf-8")
                ).hexdigest()
                self._db.execute(
                    """INSERT INTO odd_approval_events
                       (sequence, event_id, request_id, payload, previous_hash, event_hash, created_at, schema_version)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 1)""",
                    (sequence, event_id, request_id, encoded, previous_hash, event_hash, created_at),
                )
                self._db.execute("COMMIT")
            except Exception:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise
        return ApprovalEventReceipt(event_id, sequence, event_hash, created_at)

    def verify_chain(self) -> bool:
        previous_hash = _ZERO_HASH
        rows = self._db.execute(
            """SELECT sequence, event_id, request_id, created_at, payload, previous_hash, event_hash, schema_version
               FROM odd_approval_events ORDER BY sequence"""
        ).fetchall()
        for sequence, event_id, request_id, created_at, payload, recorded_previous, recorded_hash, version in rows:
            if version != self.SCHEMA_VERSION or recorded_previous != previous_hash:
                raise RuntimeError("ODD approval-event hash chain is inconsistent")
            try:
                decoded = json.loads(payload)
                if (not isinstance(decoded, dict)
                        or decoded.get("schema_version") != version
                        or decoded.get("sequence") != sequence
                        or decoded.get("event_id") != event_id
                        or decoded.get("request_id") != request_id
                        or decoded.get("created_at") != created_at):
                    raise ValueError("event payload metadata does not match its indexed columns")
                if _canonical(decoded) != payload:
                    raise ValueError("non-canonical event")
                expected = hashlib.sha256(
                    (previous_hash + "\n" + payload).encode("utf-8")
                ).hexdigest()
            except (TypeError, ValueError, json.JSONDecodeError) as exc:
                raise RuntimeError("ODD approval-event payload metadata is corrupt") from exc
            if not hmac.compare_digest(expected, recorded_hash):
                raise RuntimeError("ODD approval-event hash chain verification failed")
            previous_hash = recorded_hash
        return True
