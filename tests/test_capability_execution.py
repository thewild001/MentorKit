"""Authorization and execution-boundary security tests."""
import dataclasses
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".mentorkit"))
sys.path.insert(1, str(Path(__file__).resolve().parents[1]))

from capabilities import (
    CapabilityDescriptor, CapabilityResolver, DiscoveryProvider,
    HMACAuthorizationAuthority, HMACAuthorizationVerifier,
    StaticCapabilitySource, TrustedEntrypointRegistry,
)
from capabilities.execution import (
    AdapterOutcome, CapabilityExecutor, ExecutionFailureCode,
    ExecutionStatus, RecordingExecutionAdapter,
)
from capabilities.resolution import compute_plan_digest


def descriptor(identifier="tests:root", **extra):
    value = {
        "id": identifier, "name": "Root capability", "version": "1.0.0",
        "description": "A harmless test capability", "kind": "workflow",
        "inputs": [{"name": "prompt", "type": "string"}],
        "entrypoint": {"adapter": "recording", "key": "run"},
        "permissions": ["repository.read"], "effects": ["read-only"],
    }
    value.update(extra)
    return value


def make_plan(prompt="private input", identifier="tests:root"):
    inventory = DiscoveryProvider([StaticCapabilitySource("tests", [descriptor(identifier)])]).discover().inventory
    selected = inventory.descriptors[0]
    result = CapabilityResolver().resolve(
        inventory, selected,
        inputs_by_capability={identifier: {"prompt": prompt}},
        entrypoints=TrustedEntrypointRegistry({"recording": ["run"]}),
    )
    assert result.success
    return result.plan


class ExecutionBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.plan = make_plan()
        self.key = b"test-key-material-that-is-at-least-32-bytes"
        self.authority = HMACAuthorizationAuthority(self.key)
        self.verifier = HMACAuthorizationVerifier(self.key)
        self.adapter = RecordingExecutionAdapter()
        self.executor = CapabilityExecutor()
        self.adapters = {"recording": self.adapter}

    def authorize(self, **overrides):
        options = {
            "principal": "odd-policy",
            "policy_version": "1",
            "approval_reference": "ODD-T42-approved",
            "issued_at": 1000,
            "ttl_seconds": 60,
        }
        options.update(overrides)
        return self.authority.issue(self.plan, **options)

    def execute(self, decision=None, **kwargs):
        return self.executor.execute(
            self.plan, decision, adapters=kwargs.pop("adapters", self.adapters),
            verifier=kwargs.pop("verifier", self.verifier), now=kwargs.pop("now", 1010),
        )

    def test_authorized_plan_invokes_recording_adapter(self):
        result = self.execute(self.authorize())
        self.assertEqual(result.status, ExecutionStatus.SUCCESS)
        self.assertEqual(len(result.steps), 1)
        self.assertEqual(self.adapter.invocations, [("run", ("prompt",))])

    def test_missing_authorization_never_invokes_adapter(self):
        result = self.execute()
        self.assertEqual(result.failure.code, ExecutionFailureCode.AUTHORIZATION_MISSING)
        self.assertEqual(self.adapter.invocations, [])

    def test_invalid_signature_never_invokes_adapter(self):
        decision = self.authorize()
        forged = dataclasses.replace(decision, signature="0" * 64)
        result = self.execute(forged)
        self.assertEqual(result.failure.code, ExecutionFailureCode.AUTHORIZATION_INVALID)
        self.assertEqual(self.adapter.invocations, [])

    def test_denied_decision_never_invokes_adapter(self):
        result = self.execute(self.authorize(decision="deny"))
        self.assertEqual(result.failure.code, ExecutionFailureCode.AUTHORIZATION_DENIED)
        self.assertEqual(self.adapter.invocations, [])

    def test_expired_decision_never_invokes_adapter(self):
        result = self.execute(self.authorize(), now=1060)
        self.assertEqual(result.failure.code, ExecutionFailureCode.AUTHORIZATION_EXPIRED)
        self.assertEqual(self.adapter.invocations, [])

    def test_future_decision_never_invokes_adapter(self):
        result = self.execute(self.authorize(issued_at=1100), now=1010)
        self.assertEqual(result.failure.code, ExecutionFailureCode.AUTHORIZATION_NOT_YET_VALID)
        self.assertEqual(self.adapter.invocations, [])

    def test_replay_is_rejected(self):
        decision = self.authorize()
        first = self.execute(decision)
        second = self.execute(decision)
        self.assertEqual(first.status, ExecutionStatus.SUCCESS)
        self.assertEqual(second.failure.code, ExecutionFailureCode.AUTHORIZATION_REPLAYED)
        self.assertEqual(len(self.adapter.invocations), 1)

    def test_wrong_plan_is_rejected(self):
        other = make_plan("different input", "tests:other")
        decision = self.authorize()
        result = self.executor.execute(
            other, decision, adapters=self.adapters, verifier=self.verifier, now=1010
        )
        self.assertEqual(result.failure.code, ExecutionFailureCode.AUTHORIZATION_INVALID)
        self.assertEqual(self.adapter.invocations, [])

    def test_scope_mismatch_never_invokes_adapter(self):
        decision = self.authorize()
        altered_scope = dataclasses.replace(decision.scopes[0], permissions=("repository.write",))
        forged = dataclasses.replace(decision, scopes=(altered_scope,))
        result = self.execute(forged)
        self.assertEqual(result.failure.code, ExecutionFailureCode.AUTHORIZATION_INVALID)
        self.assertEqual(self.adapter.invocations, [])

    def test_malformed_empty_plan_fails_closed(self):
        altered = dataclasses.replace(self.plan, steps=())
        result = self.executor.execute(
            altered, self.authorize(), adapters=self.adapters, verifier=self.verifier, now=1010
        )
        self.assertEqual(result.failure.code, ExecutionFailureCode.INVALID_PLAN)
        self.assertEqual(self.adapter.invocations, [])

    def test_execution_result_and_step_results_are_immutable(self):
        result = self.execute(self.authorize())
        with self.assertRaises((AttributeError, TypeError)):
            result.status = ExecutionStatus.FAILED
        with self.assertRaises((AttributeError, TypeError)):
            result.steps[0].summary = "changed"

    def test_tampered_plan_id_is_rejected_before_authorization(self):
        altered = dataclasses.replace(self.plan, plan_id="0" * 64)
        result = self.executor.execute(
            altered, self.authorize(), adapters=self.adapters, verifier=self.verifier, now=1010
        )
        self.assertEqual(result.failure.code, ExecutionFailureCode.INVALID_PLAN)
        self.assertEqual(self.adapter.invocations, [])

    def test_tampered_input_is_rejected(self):
        step = dataclasses.replace(self.plan.steps[0], inputs=(("prompt", "changed"),))
        altered = dataclasses.replace(self.plan, steps=(step,))
        result = self.executor.execute(
            altered, self.authorize(), adapters=self.adapters, verifier=self.verifier, now=1010
        )
        self.assertEqual(result.failure.code, ExecutionFailureCode.INVALID_PLAN)
        self.assertEqual(self.adapter.invocations, [])

    def test_tampered_permission_is_rejected(self):
        step = dataclasses.replace(self.plan.steps[0], permissions=("repository.write",))
        altered = dataclasses.replace(self.plan, steps=(step,))
        result = self.executor.execute(
            altered, self.authorize(), adapters=self.adapters, verifier=self.verifier, now=1010
        )
        self.assertEqual(result.failure.code, ExecutionFailureCode.INVALID_PLAN)
        self.assertEqual(self.adapter.invocations, [])

    def test_wrong_signing_key_is_rejected(self):
        wrong = HMACAuthorizationVerifier(b"another-key-material-at-least-32-bytes")
        result = self.execute(self.authorize(), verifier=wrong)
        self.assertEqual(result.failure.code, ExecutionFailureCode.AUTHORIZATION_INVALID)
        self.assertEqual(self.adapter.invocations, [])

    def test_missing_adapter_fails_before_authorization_consumption(self):
        decision = self.authorize()
        missing = self.execute(decision, adapters={})
        self.assertEqual(missing.failure.code, ExecutionFailureCode.ADAPTER_MISSING)
        self.assertEqual(self.adapter.invocations, [])
        # Preflight did not consume the decision; a correct adapter mapping can still use it.
        retried = self.execute(decision)
        self.assertEqual(retried.status, ExecutionStatus.SUCCESS)

    def test_invalid_authorization_metadata_is_rejected(self):
        decision = self.authorize()
        forged = dataclasses.replace(decision, approval_reference="")
        result = self.execute(forged)
        self.assertEqual(result.failure.code, ExecutionFailureCode.AUTHORIZATION_INVALID)
        self.assertEqual(self.adapter.invocations, [])

    def test_authority_refuses_tampered_plan(self):
        altered = dataclasses.replace(self.plan, plan_id="tampered")
        with self.assertRaises(ValueError):
            self.authority.issue(
                altered, principal="policy", policy_version="1",
                approval_reference="approved",
            )

    def test_authority_requires_strong_key_and_explicit_approval_reference(self):
        with self.assertRaises(ValueError):
            HMACAuthorizationAuthority(b"short")
        with self.assertRaises(ValueError):
            self.authority.issue(
                self.plan, principal="policy", policy_version="1",
                approval_reference="",
            )

    def test_result_does_not_echo_input_values(self):
        result = self.execute(self.authorize())
        self.assertNotIn("private input", repr(result))
        self.assertEqual(self.adapter.invocations[0][1], ("prompt",))

    def test_adapter_exception_details_are_suppressed(self):
        class LeakyAdapter:
            def invoke(self, key, inputs):
                raise RuntimeError("secret-token-123")
        result = self.execute(self.authorize(), adapters={"recording": LeakyAdapter()})
        self.assertEqual(result.failure.code, ExecutionFailureCode.ADAPTER_ERROR)
        self.assertNotIn("secret-token-123", repr(result))
        self.assertEqual(result.steps[0].status, ExecutionStatus.FAILED)

    def test_adapter_failure_after_prior_step_is_partial(self):
        inventory = DiscoveryProvider([StaticCapabilitySource("tests", [
            descriptor("tests:dependency", inputs=[]),
            descriptor("tests:root", dependencies=[{"id": "tests:dependency", "version": ">=1.0.0"}]),
        ])]).discover().inventory
        root = next(item for item in inventory.descriptors if item.id == "tests:root")
        resolved = CapabilityResolver().resolve(
            inventory, root, inputs_by_capability={"tests:root": {"prompt": "root input"}},
            entrypoints=TrustedEntrypointRegistry({"recording": ["run"]})
        )
        plan = resolved.plan
        decision = self.authority.issue(
            plan, principal="odd-policy", policy_version="1",
            approval_reference="ODD-T42-approved", issued_at=1000,
        )
        class FailSecond:
            def __init__(self):
                self.calls = 0
            def invoke(self, key, inputs):
                self.calls += 1
                if self.calls == 2:
                    raise RuntimeError("sensitive")
                return AdapterOutcome(True, "first completed")
        result = self.executor.execute(
            plan, decision, adapters={"recording": FailSecond()},
            verifier=HMACAuthorizationVerifier(self.key), now=1010,
        )
        self.assertEqual(result.status, ExecutionStatus.PARTIAL)
        self.assertEqual(len(result.steps), 2)
        self.assertEqual(result.steps[0].status, ExecutionStatus.SUCCESS)
        self.assertEqual(result.steps[1].status, ExecutionStatus.FAILED)

    def test_plan_digest_is_shared_and_stable(self):
        self.assertEqual(compute_plan_digest(self.plan), self.plan.plan_id)
        self.assertEqual(compute_plan_digest(self.plan), compute_plan_digest(self.plan))


if __name__ == "__main__":
    unittest.main()
