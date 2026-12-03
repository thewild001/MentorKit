"""Durable, atomic replay claims for trusted host-side authorization.

This module is deliberately not imported by the agent-facing MCP bridge.
"""
from __future__ import annotations

import os
import sqlite3
import threading
import time
from pathlib import Path

from .execution import (
    AuthorizationDecision,
    ExecutionFailure,
    ExecutionFailureCode,
    HMACAuthorizationVerifier,
)
from .resolution import ResolutionPlan


class SQLiteAuthorizationClaimStore:
    """Explicit-path SQLite store for atomic, durable single-use claims.

    A claim is committed before an executor may perform its first side effect.
    This provides at-most-once authorization consumption, not exactly-once
    external effects or automatic recovery after a crash.
    """

    SCHEMA_VERSION = 1

    def __init__(self, database: str | Path):
        if not isinstance(database, (str, Path)) or not str(database).strip():
            raise ValueError("database must be an explicit SQLite path")
        if str(database) == ":memory:":
            raise ValueError("durable replay storage cannot use an in-memory database")
        database_path = Path(database).expanduser()
        if database_path.is_symlink():
            raise ValueError("authorization replay database cannot be a symlink")
        self._db = sqlite3.connect(str(database_path), timeout=5, isolation_level=None, check_same_thread=False)
        self._lock = threading.RLock()
        try:
            if os.name != "nt":
                os.chmod(database_path, 0o600)
            self._db.execute("PRAGMA busy_timeout = 5000")
            self._db.execute("PRAGMA foreign_keys = ON")
            version = self._db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, self.SCHEMA_VERSION):
                raise RuntimeError("unsupported authorization replay schema version")
            self._db.executescript("""
                CREATE TABLE IF NOT EXISTS authorization_claims (
                    decision_id TEXT NOT NULL UNIQUE,
                    nonce TEXT NOT NULL UNIQUE,
                    broker_instance_id TEXT NOT NULL,
                    claimed_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    schema_version INTEGER NOT NULL CHECK (schema_version = 1)
                );
                CREATE INDEX IF NOT EXISTS authorization_claims_expiry
                    ON authorization_claims(expires_at);
            """)
            self._db.execute(f"PRAGMA user_version = {self.SCHEMA_VERSION}")
        except Exception:
            self._db.close()
            raise

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def __enter__(self) -> "SQLiteAuthorizationClaimStore":
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()

    def claim(
        self,
        decision_id: str,
        nonce: str,
        *,
        broker_instance_id: str,
        claimed_at: int,
        expires_at: int,
    ) -> bool:
        values = (decision_id, nonce, broker_instance_id)
        if any(not isinstance(value, str) or not value.strip() or len(value) > 256 for value in values):
            raise ValueError("claim identifiers must be bounded non-empty strings")
        for name, value in (("claimed_at", claimed_at), ("expires_at", expires_at)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} must be a non-negative integer")
        if expires_at <= claimed_at:
            raise ValueError("claim expiry must be later than its claim time")
        with self._lock:
            try:
                self._db.execute("BEGIN IMMEDIATE")
                self._db.execute(
                    """INSERT INTO authorization_claims
                       (decision_id, nonce, broker_instance_id, claimed_at, expires_at, schema_version)
                       VALUES (?, ?, ?, ?, ?, 1)""",
                    (decision_id, nonce, broker_instance_id, claimed_at, expires_at),
                )
                self._db.execute("COMMIT")
                return True
            except sqlite3.IntegrityError:
                self._db.execute("ROLLBACK")
                return False
            except Exception:
                try:
                    self._db.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise


class DurableHMACAuthorizationVerifier(HMACAuthorizationVerifier):
    """HMAC verifier that adds a durable SQLite claim after all checks pass.

    The HMAC key must remain broker-private and ephemeral. Reusing the same key
    across independent broker processes is not supported by the architecture.
    """

    def __init__(
        self,
        key: bytes,
        claim_store: SQLiteAuthorizationClaimStore,
        *,
        broker_instance_id: str,
    ):
        super().__init__(key)
        if not isinstance(claim_store, SQLiteAuthorizationClaimStore):
            raise ValueError("a SQLiteAuthorizationClaimStore is required")
        if not isinstance(broker_instance_id, str) or not broker_instance_id.strip():
            raise ValueError("broker_instance_id must be a non-empty string")
        self._claim_store = claim_store
        self._broker_instance_id = broker_instance_id.strip()

    def verify_and_consume(
        self,
        decision: AuthorizationDecision | None,
        plan: ResolutionPlan,
        *,
        now: int | None = None,
    ) -> ExecutionFailure | None:
        failure = super().verify_and_consume(decision, plan, now=now)
        if failure is not None:
            return failure
        assert decision is not None  # established by the base verifier
        current = time.time() if now is None else now
        try:
            claimed = self._claim_store.claim(
                decision.decision_id,
                decision.nonce,
                broker_instance_id=self._broker_instance_id,
                claimed_at=int(current),
                expires_at=decision.expires_at,
            )
        except Exception:
            return ExecutionFailure(
                ExecutionFailureCode.AUTHORIZATION_INVALID,
                "durable authorization replay storage is unavailable",
            )
        if not claimed:
            return ExecutionFailure(
                ExecutionFailureCode.AUTHORIZATION_REPLAYED,
                "authorization decision has already been consumed",
            )
        return None
