from __future__ import annotations

import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_CAPABILITIES = ROOT / ".mentorkit" / "capabilities" / "runtime"
if str(RUNTIME_CAPABILITIES) not in sys.path:
    sys.path.insert(0, str(RUNTIME_CAPABILITIES))

from capabilities.approval import ApprovalOutcome
from capabilities.approval_cli import CLIApprovalSurface
from capabilities.approval_store import SQLiteODDApprovalEventStore
from capabilities.broker import ApprovalCommand, CapabilityApprovalBroker, current_os_principal
from capabilities.resolution import TrustedEntrypointRegistry



class _ChallengeTTYInput:
    """TTY-like input that confirms only the challenge rendered by the real surface."""

    def __init__(self):
        self.challenge = None

    def isatty(self):
        return True

    def readline(self, size=-1):
        return f"{self.challenge or 'DENY'}\n"


class _FixedTTYInput:
    """Interactive input stream returning a predetermined operator response."""

    def __init__(self, response):
        self.response = response

    def isatty(self):
        return True

    def readline(self, size=-1):
        return self.response[:size] if size >= 0 else self.response


class _TTYOutput(io.StringIO):
    def isatty(self):
        return True


class _AutoConfirmCLIApprovalSurface(CLIApprovalSurface):
    def _write_challenge(self, challenge):
        self._stdin.challenge = challenge
        super()._write_challenge(challenge)


class FakeApprovalSurface:
    def __init__(self, *, approve=True, mismatch=False):
        self.approve = approve
        self.mismatch = mismatch
        self.request = None

    def request_approval(self, request):
        self.request = request
        request_id = "forged-request" if self.mismatch else request.request_id
        return ApprovalOutcome(
            request_id, request.plan_digest, self.approve,
            "test confirmation" if self.approve else "operator denied",
        )


class CapabilityApprovalBrokerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / ".mentorkit" / "odd" / "tasks").mkdir(parents=True)
        (self.root / ".mentorkit" / "odd" / "tasks" / "demo.md").write_text(
            "# Demo task\n\nStatus: in progress\n\n## Objective\nInspect the current repository for an approved capability operation.\n", encoding="utf-8"
        )
        catalog = self.root / ".mentorkit" / "capabilities" / "catalog"
        catalog.mkdir(parents=True)
        descriptor = {
            "id": "demo:inspect",
            "name": "Repository inspection",
            "version": "1.0.0",
            "description": "Read repository metadata and report a summary.",
            "kind": "tool",
            "entrypoint": {"adapter": "test-adapter", "key": "inspect"},
            "permissions": ["repository.read"],
            "effects": ["read-only"],
            "inputs": [{"name": "query", "type": "string", "required": True}],
            "outputs": {"summary": "string"},
        }
        (catalog / "inspect.json").write_text(json.dumps(descriptor), encoding="utf-8")
        self.catalog = catalog
        self.database = self.root / "state" / "authorization.sqlite3"
        self.registry = TrustedEntrypointRegistry({"test-adapter": ["inspect"]})

    def tearDown(self):
        self.temp.cleanup()

    def _broker(self, surface):
        surface_patch = patch("capabilities.broker.CLIApprovalSurface", return_value=surface)
        principal_patch = patch("capabilities.broker.current_os_principal", return_value="test-os-user:1000")
        surface_patch.start()
        principal_patch.start()
        self.addCleanup(surface_patch.stop)
        self.addCleanup(principal_patch.stop)
        return CapabilityApprovalBroker(
            project_root=self.root,
            catalog_dir=self.catalog,
            entrypoints=self.registry,
            database=self.database,
        )

    def _command(self):
        return ApprovalCommand(
            "demo:inspect", ".mentorkit/odd/tasks/demo.md",
            {"demo:inspect": {"query": "inspect current repository"}},
        )

    def test_os_principal_comes_from_platform_identity_api(self):
        principal = current_os_principal()
        self.assertIsInstance(principal, str)
        self.assertTrue(principal.strip())
        if os.name == "nt":
            self.assertTrue(principal.startswith("windows-sam:"))
        else:
            self.assertIn(":", principal)

    def test_re_resolves_and_records_approved_odd_event_and_signed_grant(self):
        surface = FakeApprovalSurface()
        broker = self._broker(surface)
        try:
            result = broker.approve(self._command())
            self.assertTrue(result.approved)
            self.assertIsNotNone(result.authorization)
            self.assertEqual(result.authorization.approval_reference, result.event.event_id)
            self.assertEqual(result.authorization.plan_digest, result.plan_digest)
            self.assertEqual(surface.request.odd_summary, "Demo task — in progress — Objective: Inspect the current repository for an approved capability operation.")
            self.assertEqual(surface.request.scope[0].inputs[0].value_type, "string")
            self.assertEqual(surface.request.scope[0].inputs[0].length, len('"inspect current repository"'))
            self.assertTrue(broker._event_store.verify_chain())
            self.assertIsNone(
                broker._verifier.verify_and_consume(result.authorization, result.plan)
            )
            replay = broker._verifier.verify_and_consume(result.authorization, result.plan)
            self.assertIsNotNone(replay)
            self.assertEqual(replay.code.value, "AUTHORIZATION_REPLAYED")
        finally:
            broker.close()

    def test_broker_restart_invalidates_previous_in_memory_grant(self):
        first = self._broker(FakeApprovalSurface())
        result = first.approve(self._command())
        decision = result.authorization
        plan = result.plan
        first.close()

        second = self._broker(FakeApprovalSurface())
        try:
            failure = second._verifier.verify_and_consume(decision, plan)
            self.assertIsNotNone(failure)
            self.assertEqual(failure.code.value, "AUTHORIZATION_INVALID")
        finally:
            second.close()

    def test_expired_confirmation_is_recorded_as_denied(self):
        broker = self._broker(FakeApprovalSurface())
        try:
            with patch("capabilities.broker.time.time", side_effect=[1000, 1200]):
                result = broker.approve(self._command())
            self.assertFalse(result.approved)
            self.assertIsNone(result.authorization)
            row = broker._event_store._db.execute(
                "SELECT payload FROM odd_approval_events WHERE event_id=?",
                (result.event.event_id,),
            ).fetchone()
            self.assertEqual(json.loads(row[0])["decision"], "denied")
        finally:
            broker.close()

    def test_denial_is_persisted_without_authorization(self):
        broker = self._broker(FakeApprovalSurface(approve=False))
        try:
            result = broker.approve(self._command())
            self.assertFalse(result.approved)
            self.assertIsNone(result.authorization)
            row = broker._event_store._db.execute(
                "SELECT payload FROM odd_approval_events WHERE event_id=?",
                (result.event.event_id,),
            ).fetchone()
            self.assertEqual(json.loads(row[0])["decision"], "denied")
        finally:
            broker.close()

    def test_mismatched_ui_outcome_is_denied(self):
        broker = self._broker(FakeApprovalSurface(mismatch=True))
        try:
            result = broker.approve(self._command())
            self.assertFalse(result.approved)
            self.assertIsNone(result.authorization)
            self.assertEqual(result.reason, "human approval denied or unavailable")
        finally:
            broker.close()

    def test_incomplete_catalog_fails_closed(self):
        (self.catalog / "invalid.json").write_text("{", encoding="utf-8")
        broker = self._broker(FakeApprovalSurface())
        try:
            with self.assertRaisesRegex(RuntimeError, "inventory is not complete"):
                broker.approve(self._command())
        finally:
            broker.close()

    def test_odd_reference_cannot_escape_task_directory(self):
        broker = self._broker(FakeApprovalSurface())
        try:
            command = ApprovalCommand("demo:inspect", ".mentorkit/odd/tasks/../../README.md", {})
            with self.assertRaises(ValueError):
                broker.approve(command)
        finally:
            broker.close()

    def test_capability_without_explicit_permissions_or_effects_cannot_be_approved(self):
        descriptor_path = self.catalog / "inspect.json"
        descriptor = json.loads(descriptor_path.read_text(encoding="utf-8"))
        descriptor.pop("effects")
        descriptor_path.write_text(json.dumps(descriptor), encoding="utf-8")
        surface = FakeApprovalSurface()
        broker = self._broker(surface)
        try:
            with self.assertRaisesRegex(ValueError, "must explicitly declare"):
                broker.approve(self._command())
            self.assertIsNone(surface.request)
        finally:
            broker.close()

    def test_closed_odd_task_cannot_be_approved(self):
        task = self.root / ".mentorkit" / "odd" / "tasks" / "demo.md"
        task.write_text("# Demo task\n\nStatus: complete\n\n## Objective\nInspect the current repository.\n", encoding="utf-8")
        surface = FakeApprovalSurface()
        broker = self._broker(surface)
        try:
            with self.assertRaisesRegex(ValueError, "not active"):
                broker.approve(self._command())
            self.assertIsNone(surface.request)
        finally:
            broker.close()

    def test_odd_task_without_objective_fails_closed(self):
        task = self.root / ".mentorkit" / "odd" / "tasks" / "demo.md"
        task.write_text("# Demo task\n\nStatus: in progress\n", encoding="utf-8")
        surface = FakeApprovalSurface()
        broker = self._broker(surface)
        try:
            with self.assertRaisesRegex(ValueError, "Objective section"):
                broker.approve(self._command())
            self.assertIsNone(surface.request)
        finally:
            broker.close()

    def test_unknown_capability_fails_before_prompt(self):
        surface = FakeApprovalSurface()
        broker = self._broker(surface)
        try:
            with self.assertRaisesRegex(ValueError, "absent or ambiguous"):
                broker.approve(ApprovalCommand("demo:missing", ".mentorkit/odd/tasks/demo.md", {}))
            self.assertIsNone(surface.request)
        finally:
            broker.close()

    def _recording_broker(self, surface):
        descriptor_path = self.catalog / "inspect.json"
        descriptor = json.loads(descriptor_path.read_text(encoding="utf-8"))
        descriptor["entrypoint"]["adapter"] = "recording"
        descriptor_path.write_text(json.dumps(descriptor), encoding="utf-8")
        self.registry = TrustedEntrypointRegistry({"recording": ["inspect"]})
        return self._broker(surface)

    def test_approved_recording_execution_consumes_grant_and_redacts_values(self):
        surface = FakeApprovalSurface()
        broker = self._recording_broker(surface)
        try:
            result = broker.approve_and_record(self._command())
            self.assertTrue(result.approval.approved)
            self.assertIsNotNone(result.execution)
            self.assertEqual(result.execution.status.value, "SUCCESS")
            self.assertEqual(
                broker._recording_adapter.invocations,
                [("inspect", ("query",))],
            )
            self.assertNotIn("inspect current repository", repr(result.execution))
            self.assertTrue(broker._event_store.verify_chain())
            replay = broker._verifier.verify_and_consume(
                result.approval.authorization, result.approval.plan
            )
            self.assertIsNotNone(replay)
            self.assertEqual(replay.code.value, "AUTHORIZATION_REPLAYED")
        finally:
            broker.close()

    def test_real_cli_surface_drives_recording_execution_end_to_end(self):
        descriptor_path = self.catalog / "inspect.json"
        descriptor = json.loads(descriptor_path.read_text(encoding="utf-8"))
        descriptor["entrypoint"]["adapter"] = "recording"
        descriptor_path.write_text(json.dumps(descriptor), encoding="utf-8")
        self.registry = TrustedEntrypointRegistry({"recording": ["inspect"]})

        output = _TTYOutput()
        surface = _AutoConfirmCLIApprovalSurface(
            stdin=_ChallengeTTYInput(), stdout=output
        )
        with patch("capabilities.broker.CLIApprovalSurface", return_value=surface), patch(
            "capabilities.broker.current_os_principal", return_value="test-os-user:1000"
        ):
            broker = CapabilityApprovalBroker(
                project_root=self.root,
                catalog_dir=self.catalog,
                entrypoints=self.registry,
                database=self.database,
            )
        try:
            result = broker.approve_and_record(self._command())
            self.assertTrue(
                result.approval.approved,
                f"{result.approval.reason}; terminal output={output.getvalue()!r}; challenge={surface._stdin.challenge!r}",
            )
            self.assertEqual(result.execution.status.value, "SUCCESS")
            self.assertEqual(
                broker._recording_adapter.invocations,
                [("inspect", ("query",))],
            )
            rendered = output.getvalue()
            self.assertIn("SECURITY GATE", rendered)
            self.assertIn("ACTION REVIEW", rendered)
            self.assertIn("APPROVE", rendered)
            self.assertIn("REDACTED", rendered)
            self.assertNotIn("inspect current repository", rendered)
            self.assertTrue(broker._event_store.verify_chain())
            claim_count = broker._claim_store._db.execute(
                "SELECT COUNT(*) FROM authorization_claims"
            ).fetchone()[0]
            self.assertEqual(claim_count, 1)
        finally:
            broker.close()

    def test_real_cli_surface_denial_never_invokes_recording_adapter(self):
        descriptor_path = self.catalog / "inspect.json"
        descriptor = json.loads(descriptor_path.read_text(encoding="utf-8"))
        descriptor["entrypoint"]["adapter"] = "recording"
        descriptor_path.write_text(json.dumps(descriptor), encoding="utf-8")
        self.registry = TrustedEntrypointRegistry({"recording": ["inspect"]})

        output = _TTYOutput()
        surface = CLIApprovalSurface(stdin=_FixedTTYInput("DENY\\n"), stdout=output)
        with patch("capabilities.broker.CLIApprovalSurface", return_value=surface), patch(
            "capabilities.broker.current_os_principal", return_value="test-os-user:1000"
        ):
            broker = CapabilityApprovalBroker(
                project_root=self.root,
                catalog_dir=self.catalog,
                entrypoints=self.registry,
                database=self.database,
            )
        try:
            result = broker.approve_and_record(self._command())
            self.assertFalse(result.approval.approved)
            self.assertIsNone(result.execution)
            self.assertEqual(broker._recording_adapter.invocations, [])
            self.assertIn("SECURITY GATE", output.getvalue())
            self.assertIn("ACTION REVIEW", output.getvalue())
            self.assertEqual(result.approval.reason, "human approval denied or unavailable")
            event = broker._event_store._db.execute(
                "SELECT payload FROM odd_approval_events WHERE event_id=?",
                (result.approval.event.event_id,),
            ).fetchone()
            self.assertEqual(json.loads(event[0])["decision"], "denied")
            self.assertTrue(broker._event_store.verify_chain())
        finally:
            broker.close()

    def test_real_cli_surface_expiry_never_invokes_recording_adapter(self):
        descriptor_path = self.catalog / "inspect.json"
        descriptor = json.loads(descriptor_path.read_text(encoding="utf-8"))
        descriptor["entrypoint"]["adapter"] = "recording"
        descriptor_path.write_text(json.dumps(descriptor), encoding="utf-8")
        self.registry = TrustedEntrypointRegistry({"recording": ["inspect"]})

        output = _TTYOutput()
        surface = CLIApprovalSurface(stdin=_FixedTTYInput(""), stdout=output)
        with patch("capabilities.broker.CLIApprovalSurface", return_value=surface), patch(
            "capabilities.broker.current_os_principal", return_value="test-os-user:1000"
        ), patch("capabilities.broker.REQUEST_TTL_SECONDS", 0):
            broker = CapabilityApprovalBroker(
                project_root=self.root,
                catalog_dir=self.catalog,
                entrypoints=self.registry,
                database=self.database,
            )
            try:
                result = broker.approve_and_record(self._command())
                self.assertFalse(result.approval.approved)
                self.assertIsNone(result.execution)
                self.assertEqual(broker._recording_adapter.invocations, [])
                self.assertEqual(result.approval.reason, "human approval denied or unavailable")
                self.assertEqual(output.getvalue(), "")
                event = broker._event_store._db.execute(
                    "SELECT payload FROM odd_approval_events WHERE event_id=?",
                    (result.approval.event.event_id,),
                ).fetchone()
                self.assertEqual(json.loads(event[0])["decision"], "denied")
                self.assertTrue(broker._event_store.verify_chain())
            finally:
                broker.close()

    def test_denied_recording_approval_never_invokes_adapter(self):
        broker = self._recording_broker(FakeApprovalSurface(approve=False))
        try:
            result = broker.approve_and_record(self._command())
            self.assertFalse(result.approval.approved)
            self.assertIsNone(result.execution)
            self.assertEqual(broker._recording_adapter.invocations, [])
        finally:
            broker.close()

    def test_recording_execution_rejects_unsupported_adapter_before_prompt(self):
        surface = FakeApprovalSurface()
        broker = self._broker(surface)  # descriptor uses test-adapter
        try:
            with self.assertRaisesRegex(ValueError, "unsupported adapter namespaces"):
                broker.approve_and_record(self._command())
            self.assertIsNone(surface.request)
            self.assertEqual(broker._recording_adapter.invocations, [])
        finally:
            broker.close()


class ODDApprovalEventStoreTests(unittest.TestCase):
    def test_hash_chain_detects_modified_event(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "events.sqlite3"
            store = SQLiteODDApprovalEventStore(db)
            payload = {
                "schema_version": 1,
                "request_id": "request-1",
                "created_at": 100,
                "decision": "approved",
            }
            store.append(payload)
            self.assertTrue(store.verify_chain())
            store._db.execute(
                "UPDATE odd_approval_events SET event_id=?",
                ("tampered-event-id",),
            )
            with self.assertRaisesRegex(RuntimeError, "metadata"):
                store.verify_chain()
            store.close()


if __name__ == "__main__":
    unittest.main()
