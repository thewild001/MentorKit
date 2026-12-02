"""Opt-in, append-only local evidence and attributable feedback.

The SQLite hash chain detects partial/accidental modification. It is not a
signature, remote trust anchor, or protection against rewriting the full DB.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re
import secrets
import sqlite3
from typing import Any

from .lifecycle import LifecycleExecutionResult, LifecycleState
from .models import CapabilityFeedbackSignal, RankingProfile
from .resolution import ResolutionPlan, compute_plan_digest


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _bounded(value: object, field: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError(f"{field} must be a non-empty string of at most {limit} characters")
    return value.strip()


@dataclass(frozen=True, slots=True)
class EvidenceReceipt:
    execution_id: str
    correlation_id: str
    event_count: int
    terminal_state: str
    final_hash: str


@dataclass(frozen=True, slots=True)
class FeedbackReceipt:
    feedback_id: str
    execution_id: str
    actor: str
    category: str
    record_hash: str
    capability_id: str | None = None


class EvidenceIntegrityError(ValueError):
    """Raised when stored evidence fails its hash-chain or sequence checks."""


class SQLiteEvidenceStore:
    """Explicit-path SQLite store; creates no implicit files or global state."""

    def __init__(self, database: str):
        if not isinstance(database, str) or not database.strip():
            raise ValueError("database must be an explicit SQLite path")
        self._db = sqlite3.connect(database, isolation_level=None)
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.execute("PRAGMA busy_timeout = 5000")
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS executions (
                execution_id TEXT PRIMARY KEY,
                correlation_id TEXT NOT NULL,
                plan_id TEXT NOT NULL,
                terminal_state TEXT NOT NULL,
                final_hash TEXT NOT NULL,
                event_count INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS evidence_events (
                execution_id TEXT NOT NULL REFERENCES executions(execution_id),
                sequence INTEGER NOT NULL,
                payload TEXT NOT NULL,
                previous_hash TEXT NOT NULL,
                record_hash TEXT NOT NULL,
                PRIMARY KEY (execution_id, sequence)
            );
            CREATE TABLE IF NOT EXISTS feedback_chain_state (
                singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                record_count INTEGER NOT NULL,
                final_hash TEXT NOT NULL
            );
            INSERT OR IGNORE INTO feedback_chain_state VALUES (1, 0, '0000000000000000000000000000000000000000000000000000000000000000');
            CREATE TABLE IF NOT EXISTS feedback (
                feedback_id TEXT PRIMARY KEY,
                execution_id TEXT NOT NULL REFERENCES executions(execution_id),
                actor TEXT NOT NULL,
                category TEXT NOT NULL,
                rationale TEXT NOT NULL,
                previous_hash TEXT NOT NULL,
                record_hash TEXT NOT NULL
            );
            CREATE TRIGGER IF NOT EXISTS executions_no_update BEFORE UPDATE ON executions BEGIN SELECT RAISE(ABORT, 'execution evidence is append-only'); END;
            CREATE TRIGGER IF NOT EXISTS executions_no_delete BEFORE DELETE ON executions BEGIN SELECT RAISE(ABORT, 'execution evidence is append-only'); END;
            CREATE TRIGGER IF NOT EXISTS evidence_events_no_update BEFORE UPDATE ON evidence_events BEGIN SELECT RAISE(ABORT, 'execution evidence is append-only'); END;
            CREATE TRIGGER IF NOT EXISTS evidence_events_no_delete BEFORE DELETE ON evidence_events BEGIN SELECT RAISE(ABORT, 'execution evidence is append-only'); END;
            CREATE TRIGGER IF NOT EXISTS feedback_no_update BEFORE UPDATE ON feedback BEGIN SELECT RAISE(ABORT, 'feedback evidence is append-only'); END;
            CREATE TRIGGER IF NOT EXISTS feedback_no_delete BEFORE DELETE ON feedback BEGIN SELECT RAISE(ABORT, 'feedback evidence is append-only'); END;
        """)

        feedback_columns = {row[1] for row in self._db.execute("PRAGMA table_info(feedback)")}
        if "capability_id" not in feedback_columns:
            self._db.execute("ALTER TABLE feedback ADD COLUMN capability_id TEXT")
        if "schema_version" not in feedback_columns:
            self._db.execute("ALTER TABLE feedback ADD COLUMN schema_version INTEGER NOT NULL DEFAULT 1")

    def close(self) -> None:
        self._db.close()

    def __enter__(self) -> "SQLiteEvidenceStore":
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()

    def append_execution(
        self, result: LifecycleExecutionResult, plan: ResolutionPlan,
        *, correlation_id: str | None = None,
    ) -> EvidenceReceipt:
        if not isinstance(result, LifecycleExecutionResult) or not isinstance(plan, ResolutionPlan):
            raise ValueError("a lifecycle result and resolved plan are required")
        if result.plan_id != plan.plan_id or compute_plan_digest(plan) != plan.plan_id:
            raise ValueError("execution result is not bound to this valid plan")
        if not isinstance(result.state, LifecycleState) or not isinstance(result.events, tuple) or not isinstance(result.steps, tuple):
            raise ValueError("lifecycle result collections or state are malformed")
        execution_id = _bounded(result.execution_id, "execution_id", 128)
        correlation = _bounded(correlation_id or execution_id, "correlation_id", 128)
        events = []
        for sequence, event in enumerate(result.events, start=1):
            if (not isinstance(event.state, LifecycleState)
                    or isinstance(event.attempt, bool) or not isinstance(event.attempt, int) or event.attempt < 0
                    or isinstance(event.elapsed_seconds, bool) or not isinstance(event.elapsed_seconds, (int, float))
                    or event.elapsed_seconds < 0):
                raise ValueError("lifecycle event contains invalid state, attempt, or elapsed time")
            payload = {
                "kind": "lifecycle_event",
                "state": event.state.value,
                "event_type": _bounded(event.event_type, "event_type", 64),
                "capability_id": event.capability_id,
                "attempt": event.attempt,
                "elapsed_seconds": event.elapsed_seconds,
            }
            if payload["capability_id"] is not None:
                payload["capability_id"] = _bounded(payload["capability_id"], "capability_id", 255)
            events.append((sequence, payload))
        final_payload = {
            "kind": "execution_terminal",
            "plan_id": plan.plan_id,
            "root_id": plan.root_id,
            "state": result.state.value,
            "failure_code": result.failure.code.value if result.failure else None,
            "steps": [
                {
                    "capability_id": step.capability_id,
                    "version": next(item.version for item in plan.steps if item.capability_id == step.capability_id),
                    "status": step.status.value,
                    "failure_code": step.failure_code.value if step.failure_code else None,
                    "output_digest": step.output_digest,
                }
                for step in result.steps
            ],
        }
        events.append((len(events) + 1, final_payload))
        previous = "0" * 64
        records = []
        for sequence, payload in events:
            encoded = _canonical(payload)
            record_hash = _digest(previous + encoded)
            records.append((sequence, encoded, previous, record_hash))
            previous = record_hash
        try:
            self._db.execute("BEGIN IMMEDIATE")
            self._db.execute(
                "INSERT INTO executions VALUES (?, ?, ?, ?, ?, ?)",
                (execution_id, correlation, plan.plan_id, result.state.value, previous, len(records)),
            )
            self._db.executemany(
                "INSERT INTO evidence_events VALUES (?, ?, ?, ?, ?)",
                [(execution_id, *record) for record in records],
            )
            self._db.execute("COMMIT")
        except Exception:
            self._db.execute("ROLLBACK")
            raise
        return EvidenceReceipt(execution_id, correlation, len(records), result.state.value, previous)

    def verify_execution(self, execution_id: str) -> EvidenceReceipt:
        execution_id = _bounded(execution_id, "execution_id", 128)
        row = self._db.execute(
            "SELECT correlation_id, terminal_state, final_hash, event_count FROM executions WHERE execution_id=?",
            (execution_id,),
        ).fetchone()
        if row is None:
            raise KeyError(execution_id)
        correlation, terminal, expected_final, expected_count = row
        stored = self._db.execute(
            "SELECT sequence, payload, previous_hash, record_hash FROM evidence_events WHERE execution_id=? ORDER BY sequence",
            (execution_id,),
        ).fetchall()
        previous = "0" * 64
        if len(stored) != expected_count:
            raise EvidenceIntegrityError("evidence event count mismatch")
        for expected_sequence, (sequence, payload, previous_hash, record_hash) in enumerate(stored, start=1):
            if sequence != expected_sequence or previous_hash != previous:
                raise EvidenceIntegrityError("evidence sequence or previous hash mismatch")
            if _digest(previous + payload) != record_hash:
                raise EvidenceIntegrityError("evidence record hash mismatch")
            try:
                json.loads(payload)
            except (TypeError, ValueError) as exc:
                raise EvidenceIntegrityError("evidence payload is invalid") from exc
            previous = record_hash
        if previous != expected_final:
            raise EvidenceIntegrityError("execution final hash mismatch")
        return EvidenceReceipt(execution_id, correlation, len(stored), terminal, previous)

    def append_feedback(
        self, execution_id: str, *, actor: str, category: str, rationale: str,
        capability_id: str | None = None,
    ) -> FeedbackReceipt:
        execution_id = _bounded(execution_id, "execution_id", 128)
        actor = _bounded(actor, "actor", 128)
        rationale = _bounded(rationale, "rationale", 1000)
        category = _bounded(category, "category", 32).casefold()
        allowed = {"useful", "incorrect", "incomplete", "unsafe", "other"}
        if category not in allowed:
            raise ValueError("unsupported feedback category")
        if capability_id is not None:
            capability_id = _bounded(capability_id, "capability_id", 255)
        feedback_id = secrets.token_hex(16)
        try:
            self._db.execute("BEGIN IMMEDIATE")
            self.verify_feedback_chain()
            exists = self._db.execute(
                "SELECT 1 FROM executions WHERE execution_id=?", (execution_id,)
            ).fetchone()
            if exists is None:
                raise KeyError(execution_id)
            if capability_id is not None and capability_id not in self._execution_capability_ids(execution_id):
                raise ValueError("feedback capability_id is not part of the referenced execution")
            previous_row = self._db.execute(
                "SELECT record_hash FROM feedback ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
            previous = previous_row[0] if previous_row else "0" * 64
            payload = _canonical({
                "feedback_id": feedback_id, "execution_id": execution_id,
                "actor": actor, "category": category, "rationale": rationale,
                "capability_id": capability_id,
            })
            record_hash = _digest(previous + payload)
            self._db.execute(
                "INSERT INTO feedback (feedback_id, execution_id, actor, category, rationale, previous_hash, record_hash, capability_id, schema_version) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 2)",
                (feedback_id, execution_id, actor, category, rationale, previous, record_hash, capability_id),
            )
            self._db.execute(
                "UPDATE feedback_chain_state SET record_count=record_count+1, final_hash=? WHERE singleton=1",
                (record_hash,),
            )
            self._db.execute("COMMIT")
        except Exception:
            self._db.execute("ROLLBACK")
            raise
        return FeedbackReceipt(feedback_id, execution_id, actor, category, record_hash, capability_id)

    def verify_feedback_chain(self) -> int:
        rows = self._db.execute(
            "SELECT feedback_id, execution_id, actor, category, rationale, previous_hash, record_hash, capability_id, schema_version FROM feedback ORDER BY rowid"
        ).fetchall()
        previous = "0" * 64
        state = self._db.execute(
            "SELECT record_count, final_hash FROM feedback_chain_state WHERE singleton=1"
        ).fetchone()
        if state is None or state[0] != len(rows):
            raise EvidenceIntegrityError("feedback event count mismatch")
        for row in rows:
            feedback_id, execution_id, actor, category, rationale, previous_hash, record_hash, capability_id, schema_version = row
            if previous_hash != previous:
                raise EvidenceIntegrityError("feedback previous hash mismatch")
            payload_data = {
                "feedback_id": feedback_id, "execution_id": execution_id,
                "actor": actor, "category": category, "rationale": rationale,
            }
            if schema_version == 2:
                payload_data["capability_id"] = capability_id
            elif schema_version != 1:
                raise EvidenceIntegrityError("unsupported feedback schema version")
            payload = _canonical(payload_data)
            if _digest(previous + payload) != record_hash:
                raise EvidenceIntegrityError("feedback record hash mismatch")
            previous = record_hash
        if previous != state[1]:
            raise EvidenceIntegrityError("feedback final hash mismatch")
        return len(rows)

    def _execution_capability_ids(self, execution_id: str) -> set[str]:
        self.verify_execution(execution_id)
        row = self._db.execute(
            "SELECT payload FROM evidence_events WHERE execution_id=? ORDER BY sequence DESC LIMIT 1",
            (execution_id,),
        ).fetchone()
        try:
            terminal = json.loads(row[0]) if row else {}
            if terminal.get("kind") != "execution_terminal":
                raise ValueError("terminal event missing")
            return {step["capability_id"] for step in terminal["steps"]}
        except (TypeError, KeyError, ValueError) as exc:
            raise EvidenceIntegrityError("execution terminal evidence has no valid capability list") from exc

    def ranking_profile(self) -> RankingProfile:
        """Build a ranking-only profile from verified capability-targeted feedback."""
        self.verify_feedback_chain()
        rows = self._db.execute(
            "SELECT DISTINCT execution_id FROM feedback WHERE capability_id IS NOT NULL"
        ).fetchall()
        valid_capabilities = {execution_id: self._execution_capability_ids(execution_id) for (execution_id,) in rows}
        feedback_rows = self._db.execute(
            "SELECT execution_id, category, capability_id FROM feedback WHERE capability_id IS NOT NULL ORDER BY rowid"
        ).fetchall()
        aggregates: dict[str, dict[str, int]] = {}
        for execution_id, category, capability_id in feedback_rows:
            if capability_id not in valid_capabilities.get(execution_id, set()):
                raise EvidenceIntegrityError("feedback target is absent from execution evidence")
            counts = aggregates.setdefault(capability_id, {key: 0 for key in ("useful", "incorrect", "incomplete", "unsafe", "other")})
            if category not in counts:
                raise EvidenceIntegrityError("feedback category is invalid")
            counts[category] += 1
        return RankingProfile(feedback=tuple(
            CapabilityFeedbackSignal(capability_id=capability_id, **counts)
            for capability_id, counts in sorted(aggregates.items(), key=lambda item: item[0].casefold())
        )).validated()

    def list_feedback(self, execution_id: str) -> tuple[FeedbackReceipt, ...]:
        execution_id = _bounded(execution_id, "execution_id", 128)
        rows = self._db.execute(
            "SELECT feedback_id, actor, category, record_hash, capability_id FROM feedback WHERE execution_id=? ORDER BY rowid",
            (execution_id,),
        ).fetchall()
        return tuple(FeedbackReceipt(row[0], execution_id, row[1], row[2], row[3], row[4]) for row in rows)
