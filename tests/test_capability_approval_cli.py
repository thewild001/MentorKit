from __future__ import annotations

import io
import re
from contextlib import redirect_stderr
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_CAPABILITIES = ROOT / ".mentorkit" / "capabilities" / "runtime"
if str(RUNTIME_CAPABILITIES) not in sys.path:
    sys.path.insert(0, str(RUNTIME_CAPABILITIES))

from capabilities.approval import (
    ApprovalRequest, ApprovalScopeItem, InputDisclosure,
)
from capabilities.approval_cli import CLIApprovalSurface
from capabilities.approve import main as approval_cli_main


class TTYStringIO(io.StringIO):
    def isatty(self):
        return True


class ApprovalCLITests(unittest.TestCase):
    def setUp(self):
        self.digest = "a" * 64
        self.request = ApprovalRequest(
            schema_version=1,
            request_id="req-123",
            odd_reference=".mentorkit/odd/tasks/example.md#T4",
            principal="local-user",
            policy_version="policy-v1",
            expires_at=4_000_000_000,
            plan_digest=self.digest,
            scope=(ApprovalScopeItem(
                capability_id="repo:inspect",
                name="Repository inspection",
                description="Read the current repository state and summarize tracked changes.",
                source="project-catalog",
                descriptor_fingerprint="c" * 64,
                version="1.2.3",
                adapter="host-readonly",
                entrypoint_key="inspect",
                permissions=("repository.read",),
                effects=("read-only",),
                inputs=(InputDisclosure("query", "string", 17, "b" * 64),),
            ),),
        )

    def test_exact_digest_challenge_approves_ui_request(self):
        stdin = TTYStringIO(f"APPROVE {self.digest[:12]}\n")
        stdout = TTYStringIO()
        outcome = CLIApprovalSurface(stdin=stdin, stdout=stdout).request_approval(self.request)
        self.assertTrue(outcome.approved)
        self.assertEqual(outcome.request_id, self.request.request_id)
        self.assertEqual(outcome.plan_digest, self.digest)
        rendered = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", stdout.getvalue())
        rendered = " ".join(rendered.split())
        self.assertIn("Plan SHA-256", rendered)
        self.assertIn("Purpose: Read the current repository state", rendered)
        self.assertIn("Principal: local-user", rendered)
        self.assertIn("values: REDACTED", rendered)
        self.assertNotIn("private input", rendered)

    def test_security_gate_brand_and_plan_details_are_rendered(self):
        stdout = TTYStringIO()
        outcome = CLIApprovalSurface(
            stdin=TTYStringIO(f"APPROVE {self.digest[:12]}\n"), stdout=stdout
        ).request_approval(self.request)
        self.assertTrue(outcome.approved)
        rendered = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", stdout.getvalue())
        rendered = " ".join(rendered.split())
        self.assertIn("SECURITY GATE", rendered)
        self.assertIn("ACTION REVIEW", rendered)
        self.assertIn("Plan SHA-256", rendered)
        self.assertIn("Expires:", rendered)
        self.assertNotIn("Expires (Unix)", rendered)
        self.assertIn("Effects", rendered)
        self.assertIn("APPROVE", rendered)

    def test_plain_fallback_works_without_rich(self):
        import builtins
        real_import = builtins.__import__

        def import_without_rich(name, *args, **kwargs):
            if name == "rich" or name.startswith("rich."):
                raise ImportError("Rich intentionally unavailable in this test")
            return real_import(name, *args, **kwargs)

        stdout = TTYStringIO()
        with patch("builtins.__import__", side_effect=import_without_rich):
            outcome = CLIApprovalSurface(
                stdin=TTYStringIO(f"APPROVE {self.digest[:12]}\n"), stdout=stdout
            ).request_approval(self.request)
        self.assertTrue(outcome.approved)
        self.assertIn("MENTORKIT · SECURITY GATE", stdout.getvalue())
        self.assertIn("Plan SHA-256", stdout.getvalue())

    def test_expired_request_is_denied_before_prompt(self):
        import dataclasses
        expired = dataclasses.replace(self.request, expires_at=1)
        stdout = TTYStringIO()
        outcome = CLIApprovalSurface(
            stdin=TTYStringIO(f"APPROVE {self.digest[:12]}\n"), stdout=stdout
        ).request_approval(expired)
        self.assertFalse(outcome.approved)
        self.assertEqual(outcome.plan_digest, self.digest)
        self.assertEqual(stdout.getvalue(), "")

    def test_wrong_phrase_denies(self):
        outcome = CLIApprovalSurface(
            stdin=TTYStringIO("yes\n"), stdout=TTYStringIO()
        ).request_approval(self.request)
        self.assertFalse(outcome.approved)

    def test_non_interactive_stdin_fails_closed(self):
        outcome = CLIApprovalSurface(
            stdin=io.StringIO(f"APPROVE {self.digest[:12]}\n"),
            stdout=TTYStringIO(),
        ).request_approval(self.request)
        self.assertFalse(outcome.approved)
        self.assertIn("interactive terminal required", outcome.reason)

    def test_non_interactive_stdout_fails_closed(self):
        outcome = CLIApprovalSurface(
            stdin=TTYStringIO(f"APPROVE {self.digest[:12]}\n"),
            stdout=io.StringIO(),
        ).request_approval(self.request)
        self.assertFalse(outcome.approved)

    def test_incomplete_input_denies(self):
        outcome = CLIApprovalSurface(
            stdin=TTYStringIO(f"APPROVE {self.digest[:12]}"),
            stdout=TTYStringIO(),
        ).request_approval(self.request)
        self.assertFalse(outcome.approved)

    def test_terminal_control_characters_are_removed(self):
        malicious = ApprovalRequest(
            schema_version=1,
            request_id="req-123",
            odd_reference="odd\x1b[2J/tasks/example.md",
            principal="local-user",
            policy_version="policy-v1",
            expires_at=4_000_000_000,
            plan_digest=self.digest,
            scope=(ApprovalScopeItem(
                capability_id="repo:\x1b[31minspect",
                name="Inspection",
                description="Read repository state.",
                source="project-catalog",
                descriptor_fingerprint="c" * 64,
                version="1.2.3",
                adapter="host-readonly",
                entrypoint_key="inspect",
                permissions=("repository.read",),
                effects=("read-only",),
            ),),
        )
        stdout = TTYStringIO()
        CLIApprovalSurface(
            stdin=TTYStringIO("no\n"), stdout=stdout
        ).request_approval(malicious)
        rendered = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", stdout.getvalue())
        self.assertNotIn("\x1b", rendered)
        self.assertIn("repo: [31minspect", rendered)

    def test_line_breaks_in_untrusted_text_remain_separators(self):
        from dataclasses import replace

        malicious = replace(
            self.request, odd_reference=".mentorkit/odd/tasks/example.md\nDO NOT APPROVE"
        )
        stdout = TTYStringIO()
        CLIApprovalSurface(stdin=TTYStringIO("no\n"), stdout=stdout).request_approval(malicious)
        rendered = stdout.getvalue()
        self.assertIn(".mentorkit/odd/tasks/example.md DO NOT APPROVE", rendered)
        self.assertNotIn("example.mdDO NOT", rendered)

    def test_cli_has_no_confirmation_flag(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as raised:
                approval_cli_main(["--entrypoints", "registry.json", "--request", "request.json", "--yes"])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("unrecognized arguments", stderr.getvalue())

    def test_contract_rejects_non_integer_schema_version(self):
        with self.assertRaises(ValueError):
            ApprovalRequest(1.0, "req", "odd-task", "local-user", "policy-v1", 4_000_000_000, self.digest, self.request.scope)

    def test_contract_rejects_oversized_scope(self):
        with self.assertRaises(ValueError):
            ApprovalRequest(1, "req", "odd-task", "local-user", "policy-v1", 4_000_000_000, self.digest, tuple(
                ApprovalScopeItem("cap", "Cap", "Description", "source", "c" * 64, "1.0.0", "adapter", "key", (), ())
                for _ in range(129)
            ))


if __name__ == "__main__":
    unittest.main()
