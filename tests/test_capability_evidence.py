"""Evidence persistence, integrity, output validation, and feedback isolation tests."""
import json
import hashlib
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".mentorkit"))
sys.path.insert(1, str(Path(__file__).resolve().parents[1]))

from capabilities import (
    CapabilityDescriptor, CapabilityResolver, DiscoveryProvider,
    HMACAuthorizationAuthority, HMACAuthorizationVerifier, LifecycleAdapterOutcome,
    CapabilityLifecycleExecutor, StaticCapabilitySource, TrustedEntrypointRegistry,
)
from capabilities.evidence import EvidenceIntegrityError, SQLiteEvidenceStore


def build_plan():
    descriptor = {
        "id": "evidence:root", "name": "Evidence", "version": "1.0.0",
        "description": "Evidence test", "kind": "workflow",
        "inputs": [{"name": "prompt", "type": "string"}],
        "outputs": {"count": "integer", "ok": "boolean"},
        "entrypoint": {"adapter": "evidence-test", "key": "run"},
    }
    inventory = DiscoveryProvider([StaticCapabilitySource("evidence", [descriptor])]).discover().inventory
    plan = CapabilityResolver().resolve(
        inventory, inventory.descriptors[0],
        inputs_by_capability={"evidence:root": {"prompt": "private input"}},
        entrypoints=TrustedEntrypointRegistry({"evidence-test": ["run"]}),
    ).plan
    return plan


class Adapter:
    supports_idempotency = False
    def __init__(self, output=None):
        self.output = output
    def invoke(self, key, inputs, context):
        return LifecycleAdapterOutcome(True, "adapter summary must not be persisted", output=self.output)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.plan = build_plan()
        self.key = b"evidence-test-key-material-at-least-32-bytes"
        self.authority = HMACAuthorizationAuthority(self.key)
        self.verifier = HMACAuthorizationVerifier(self.key)

    def run_execution(self, output):
        decision = self.authority.issue(
            self.plan, principal="test-policy", policy_version="1",
            approval_reference="ODD-approved", issued_at=1000,
        )
        return CapabilityLifecycleExecutor().execute(
            self.plan, decision, adapters={"evidence-test": Adapter(output)},
            verifier=self.verifier, now=1010,
        )

    def test_descriptor_output_contract_is_fingerprinted(self):
        original = self.plan.steps[0]
        altered_step = __import__("dataclasses").replace(original, outputs=(("count", "string"), ("ok", "boolean")))
        altered = __import__("dataclasses").replace(self.plan, steps=(altered_step,))
        from capabilities.resolution import compute_plan_digest
        self.assertNotEqual(compute_plan_digest(self.plan), compute_plan_digest(altered))

    def test_declared_output_is_validated_and_only_digest_is_persisted(self):
        result = self.run_execution({"count": 3, "ok": True})
        self.assertTrue(result.success)
        self.assertIsNotNone(result.steps[0].output_digest)
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteEvidenceStore(str(Path(tmp) / "evidence.sqlite")) as store:
                receipt = store.append_execution(result, self.plan, correlation_id="trace-123")
                verified = store.verify_execution(result.execution_id)
                self.assertEqual(receipt.final_hash, verified.final_hash)
                raw = store._db.execute("SELECT payload FROM evidence_events").fetchall()
                serialized = json.dumps(raw)
                self.assertNotIn("private input", serialized)
                self.assertNotIn("adapter summary", serialized)
                self.assertNotIn('"count": 3', serialized)
                self.assertIn(result.steps[0].output_digest, serialized)

    def test_invalid_output_fails_closed_before_success(self):
        result = self.run_execution({"count": True, "ok": True})
        self.assertFalse(result.success)
        self.assertEqual(result.steps[0].status.value, "FAILED")

    def test_missing_or_extra_output_fields_fail_closed(self):
        for output in ({"count": 1}, {"count": 1, "ok": True, "extra": "x"}):
            result = self.run_execution(output)
            self.assertFalse(result.success)

    def test_tampered_event_is_detected(self):
        result = self.run_execution({"count": 1, "ok": True})
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteEvidenceStore(str(Path(tmp) / "evidence.sqlite")) as store:
                store.append_execution(result, self.plan)
                store._db.execute("DROP TRIGGER evidence_events_no_update")
                store._db.execute("UPDATE evidence_events SET payload=? WHERE sequence=1", ('{"tampered":true}',))
                with self.assertRaises(EvidenceIntegrityError):
                    store.verify_execution(result.execution_id)

    def test_duplicate_execution_append_is_rejected_atomically(self):
        result = self.run_execution({"count": 1, "ok": True})
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteEvidenceStore(str(Path(tmp) / "evidence.sqlite")) as store:
                store.append_execution(result, self.plan)
                with self.assertRaises(Exception):
                    store.append_execution(result, self.plan)
                self.assertEqual(store.verify_execution(result.execution_id).event_count, len(result.events) + 1)

    def test_feedback_requires_existing_execution_and_is_attributable(self):
        result = self.run_execution({"count": 1, "ok": True})
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteEvidenceStore(str(Path(tmp) / "evidence.sqlite")) as store:
                with self.assertRaises(KeyError):
                    store.append_feedback("missing", actor="reviewer", category="useful", rationale="ok")
                store.append_execution(result, self.plan)
                feedback = store.append_feedback(
                    result.execution_id, actor="reviewer-1", category="incomplete",
                    rationale="The result omitted one required check.",
                )
                self.assertEqual(feedback.actor, "reviewer-1")
                self.assertEqual(len(store.list_feedback(result.execution_id)), 1)
                self.assertEqual(store.verify_feedback_chain(), 1)
                self.assertEqual(store.ranking_profile().feedback, ())
                targeted = store.append_feedback(
                    result.execution_id, actor="reviewer-2", category="useful",
                    rationale="Capability result was useful.", capability_id="evidence:root",
                )
                self.assertEqual(targeted.capability_id, "evidence:root")
                profile = store.ranking_profile()
                self.assertEqual(profile.feedback[0].capability_id, "evidence:root")
                self.assertEqual(profile.feedback[0].useful, 1)
                self.assertEqual(store.verify_feedback_chain(), 2)

    def test_legacy_feedback_rows_survive_schema_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            database = str(Path(tmp) / "legacy.sqlite")
            db = sqlite3.connect(database)
            db.executescript("""
                CREATE TABLE executions (
                    execution_id TEXT PRIMARY KEY, correlation_id TEXT NOT NULL,
                    plan_id TEXT NOT NULL, terminal_state TEXT NOT NULL,
                    final_hash TEXT NOT NULL, event_count INTEGER NOT NULL
                );
                CREATE TABLE evidence_events (
                    execution_id TEXT NOT NULL REFERENCES executions(execution_id),
                    sequence INTEGER NOT NULL, payload TEXT NOT NULL,
                    previous_hash TEXT NOT NULL, record_hash TEXT NOT NULL,
                    PRIMARY KEY (execution_id, sequence)
                );
                CREATE TABLE feedback_chain_state (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    record_count INTEGER NOT NULL, final_hash TEXT NOT NULL
                );
                INSERT INTO feedback_chain_state VALUES (1, 0, '0000000000000000000000000000000000000000000000000000000000000000');
                CREATE TABLE feedback (
                    feedback_id TEXT PRIMARY KEY,
                    execution_id TEXT NOT NULL REFERENCES executions(execution_id),
                    actor TEXT NOT NULL, category TEXT NOT NULL, rationale TEXT NOT NULL,
                    previous_hash TEXT NOT NULL, record_hash TEXT NOT NULL
                );
                INSERT INTO executions VALUES ('legacy-exec', 'legacy-trace', 'plan', 'SUCCEEDED', 'hash', 1);
            """)
            data = {
                "feedback_id": "legacy-feedback", "execution_id": "legacy-exec",
                "actor": "reviewer", "category": "useful", "rationale": "legacy note",
            }
            payload = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            previous = "0" * 64
            record_hash = hashlib.sha256((previous + payload).encode("utf-8")).hexdigest()
            db.execute("INSERT INTO feedback VALUES (?, ?, ?, ?, ?, ?, ?)", (
                data["feedback_id"], data["execution_id"], data["actor"],
                data["category"], data["rationale"], previous, record_hash,
            ))
            db.execute("UPDATE feedback_chain_state SET record_count=1, final_hash=?", (record_hash,))
            db.commit()
            db.close()
            with SQLiteEvidenceStore(database) as store:
                self.assertEqual(store.verify_feedback_chain(), 1)
                self.assertEqual(store.ranking_profile().feedback, ())

    def test_feedback_target_must_exist_in_execution_plan(self):
        result = self.run_execution({"count": 1, "ok": True})
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteEvidenceStore(str(Path(tmp) / "evidence.sqlite")) as store:
                store.append_execution(result, self.plan)
                with self.assertRaisesRegex(ValueError, "not part"):
                    store.append_feedback(result.execution_id, actor="reviewer", category="useful",
                        rationale="Wrong target", capability_id="unrelated:capability")

    def test_storage_api_rejects_updates_and_deletes(self):
        result = self.run_execution({"count": 1, "ok": True})
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteEvidenceStore(str(Path(tmp) / "evidence.sqlite")) as store:
                store.append_execution(result, self.plan)
                with self.assertRaises(Exception):
                    store._db.execute("DELETE FROM evidence_events")
                with self.assertRaises(Exception):
                    store._db.execute("UPDATE executions SET terminal_state='FAILED'")

    def test_feedback_chain_detects_removal_of_last_record(self):
        result = self.run_execution({"count": 1, "ok": True})
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteEvidenceStore(str(Path(tmp) / "evidence.sqlite")) as store:
                store.append_execution(result, self.plan)
                store.append_feedback(result.execution_id, actor="reviewer", category="useful", rationale="Good")
                store._db.execute("DROP TRIGGER feedback_no_delete")
                store._db.execute("DELETE FROM feedback")
                with self.assertRaises(EvidenceIntegrityError):
                    store.verify_feedback_chain()


    def test_partial_execution_is_persisted_with_completed_steps(self):
        dependency = {
            "id": "evidence:dependency", "name": "Dependency", "version": "1.0.0",
            "description": "Dependency", "kind": "workflow",
            "inputs": [{"name": "prompt", "type": "string"}],
            "outputs": {"count": "integer", "ok": "boolean"},
            "entrypoint": {"adapter": "evidence-test", "key": "run"},
        }
        root = {
            "id": "evidence:root", "name": "Root", "version": "1.0.0",
            "description": "Root", "kind": "workflow",
            "dependencies": [{"id": "evidence:dependency", "version": ">=1.0.0"}],
            "inputs": [{"name": "prompt", "type": "string"}],
            "outputs": {"count": "integer", "ok": "boolean"},
            "entrypoint": {"adapter": "evidence-test", "key": "run"},
        }
        inventory = DiscoveryProvider([StaticCapabilitySource("evidence", [dependency, root])]).discover().inventory
        plan = CapabilityResolver().resolve(
            inventory, next(item for item in inventory.descriptors if item.id == "evidence:root"),
            inputs_by_capability={
                "evidence:dependency": {"prompt": "private"},
                "evidence:root": {"prompt": "private"},
            },
            entrypoints=TrustedEntrypointRegistry({"evidence-test": ["run"]}),
        ).plan
        class FailsSecond:
            supports_idempotency = False
            def __init__(self):
                self.calls = 0
            def invoke(self, key, inputs, context):
                self.calls += 1
                if self.calls == 1:
                    return LifecycleAdapterOutcome(True, "ok", output={"count": 1, "ok": True})
                return LifecycleAdapterOutcome(False, "do not persist this summary")
        adapter = FailsSecond()
        decision = self.authority.issue(
            plan, principal="test-policy", policy_version="1",
            approval_reference="ODD-approved", issued_at=1000,
        )
        result = CapabilityLifecycleExecutor().execute(
            plan, decision, adapters={"evidence-test": adapter},
            verifier=HMACAuthorizationVerifier(self.key), now=1010,
        )
        self.assertEqual(result.state.value, "FAILED")
        self.assertEqual([step.status.value for step in result.steps], ["SUCCESS", "FAILED"])
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteEvidenceStore(str(Path(tmp) / "evidence.sqlite")) as store:
                receipt = store.append_execution(result, plan)
                self.assertEqual(receipt.terminal_state, "FAILED")
                self.assertEqual(store.verify_execution(result.execution_id).event_count, len(result.events) + 1)

    def test_feedback_rejects_unbounded_or_unknown_values(self):
        result = self.run_execution({"count": 1, "ok": True})
        with tempfile.TemporaryDirectory() as tmp:
            with SQLiteEvidenceStore(str(Path(tmp) / "evidence.sqlite")) as store:
                store.append_execution(result, self.plan)
                with self.assertRaises(ValueError):
                    store.append_feedback(result.execution_id, actor="x", category="grant-admin", rationale="no")
                with self.assertRaises(ValueError):
                    store.append_feedback(result.execution_id, actor="x", category="other", rationale="x" * 1001)


if __name__ == "__main__":
    unittest.main()
