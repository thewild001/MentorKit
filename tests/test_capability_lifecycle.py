"""Lifecycle state, timeout, cancellation, retry and idempotency tests."""
import dataclasses
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".mentorkit"))
sys.path.insert(1, str(Path(__file__).resolve().parents[1]))

from capabilities import (
    CapabilityDescriptor, CapabilityResolver, DiscoveryProvider,
    HMACAuthorizationAuthority, HMACAuthorizationVerifier,
    StaticCapabilitySource, TrustedEntrypointRegistry,
)
from capabilities.execution import ExecutionFailureCode
from capabilities.lifecycle import (
    CancellationToken, CapabilityLifecycleExecutor, LifecycleAdapterOutcome,
    LifecycleState, RetryPolicy, _StateMachine,
)


def descriptor(identifier="tests:root", *, idempotent=False, dependencies=()):
    return {
        "id": identifier, "name": identifier, "version": "1.0.0",
        "description": "Lifecycle test capability", "kind": "workflow",
        "dependencies": list(dependencies),
        "inputs": [{"name": "prompt", "type": "string"}],
        "entrypoint": {"adapter": "lifecycle-test", "key": "run"},
        "permissions": ["repository.read"], "effects": ["read-only"],
        "idempotent": idempotent,
    }


def make_plan(*, idempotent=False, dependency=False):
    items = [descriptor("tests:root", idempotent=idempotent)]
    if dependency:
        items = [
            descriptor("tests:dependency", idempotent=idempotent),
            descriptor("tests:root", idempotent=idempotent,
                       dependencies=[{"id": "tests:dependency", "version": ">=1.0.0"}]),
        ]
    inventory = DiscoveryProvider([StaticCapabilitySource("tests", items)]).discover().inventory
    root = next(item for item in inventory.descriptors if item.id == "tests:root")
    supplied = {item.id: {"prompt": "sensitive prompt"} for item in inventory.descriptors}
    result = CapabilityResolver().resolve(
        inventory, root, inputs_by_capability=supplied,
        entrypoints=TrustedEntrypointRegistry({"lifecycle-test": ["run"]}),
    )
    assert result.success
    return result.plan


class TestAdapter:
    supports_idempotency = True

    def __init__(self, callback=None):
        self.callback = callback
        self.calls = []

    def invoke(self, key, inputs, context):
        self.calls.append((key, tuple(sorted(inputs)), context.attempt, context.idempotency_key))
        if self.callback:
            return self.callback(context)
        return LifecycleAdapterOutcome(True, "completed")


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.key = b"lifecycle-test-key-material-32-bytes-min"
        self.authority = HMACAuthorizationAuthority(self.key)
        self.verifier = HMACAuthorizationVerifier(self.key)
        self.executor = CapabilityLifecycleExecutor()
        self.plan = make_plan()

    def authorize(self, plan=None):
        return self.authority.issue(
            plan or self.plan, principal="odd-policy", policy_version="1",
            approval_reference="ODD-T42-approved", issued_at=1000,
        )

    def execute(self, adapter, **kwargs):
        return self.executor.execute(
            kwargs.pop("plan", self.plan), kwargs.pop("authorization", self.authorize()),
            adapters={"lifecycle-test": adapter}, verifier=kwargs.pop("verifier", self.verifier),
            now=1010, **kwargs,
        )

    def test_success_has_explicit_terminal_state_and_events(self):
        adapter = TestAdapter()
        result = self.execute(adapter)
        self.assertTrue(result.success)
        self.assertEqual(result.state, LifecycleState.SUCCEEDED)
        self.assertEqual(result.steps[0].status.value, "SUCCESS")
        self.assertEqual([event.state for event in result.events],
                         [LifecycleState.PENDING, LifecycleState.RUNNING, LifecycleState.RUNNING,
                          LifecycleState.RUNNING, LifecycleState.SUCCEEDED])

    def test_cancellation_is_cooperative_and_stops_following_steps(self):
        plan = make_plan(dependency=True)
        token = CancellationToken()
        adapter = TestAdapter(lambda context: (token.cancel(), LifecycleAdapterOutcome(True, "done"))[1])
        result = self.execute(adapter, plan=plan, authorization=self.authorize(plan), cancellation=token)
        self.assertEqual(result.state, LifecycleState.CANCELLED)
        self.assertEqual(len(adapter.calls), 1)
        self.assertEqual(result.failure.code, ExecutionFailureCode.CANCELLED)

    def test_timeout_is_checked_after_adapter_returns(self):
        def slow(context):
            while time.monotonic() < context.deadline_monotonic + 0.005:
                pass
            return LifecycleAdapterOutcome(True, "finished late")
        adapter = TestAdapter(slow)
        result = self.execute(adapter, timeout_seconds=0.05)
        self.assertEqual(len(adapter.calls), 1)
        self.assertEqual(result.state, LifecycleState.TIMED_OUT)
        self.assertEqual(result.failure.code, ExecutionFailureCode.TIMED_OUT)

    def test_retry_uses_same_idempotency_key_for_same_capability(self):
        plan = make_plan(idempotent=True)
        outcomes = iter([
            LifecycleAdapterOutcome(False, "temporary", retryable=True),
            LifecycleAdapterOutcome(True, "completed"),
        ])
        adapter = TestAdapter(lambda context: next(outcomes))
        result = self.execute(adapter, plan=plan, authorization=self.authorize(plan),
                              retry_policy=RetryPolicy(max_attempts=2))
        self.assertTrue(result.success)
        self.assertEqual(len(adapter.calls), 2)
        self.assertEqual(adapter.calls[0][3], adapter.calls[1][3])
        self.assertEqual([call[2] for call in adapter.calls], [1, 2])

    def test_new_execution_gets_a_new_idempotency_key(self):
        plan = make_plan(idempotent=True)
        first_adapter = TestAdapter()
        first = self.execute(first_adapter, plan=plan, authorization=self.authorize(plan))
        second_adapter = TestAdapter()
        second = self.execute(
            second_adapter, plan=plan, authorization=self.authorize(plan),
            verifier=HMACAuthorizationVerifier(self.key),
        )
        self.assertTrue(first.success)
        self.assertTrue(second.success)
        self.assertNotEqual(first.execution_id, second.execution_id)
        self.assertNotEqual(first_adapter.calls[0][3], second_adapter.calls[0][3])

    def test_non_idempotent_capability_is_never_retried(self):
        outcomes = iter([LifecycleAdapterOutcome(False, "temporary", True),
                         LifecycleAdapterOutcome(True, "must not run")])
        adapter = TestAdapter(lambda context: next(outcomes))
        result = self.execute(adapter, retry_policy=RetryPolicy(max_attempts=3))
        self.assertEqual(result.state, LifecycleState.FAILED)
        self.assertEqual(len(adapter.calls), 1)

    def test_adapter_must_declare_idempotency_support(self):
        plan = make_plan(idempotent=True)
        adapter = TestAdapter(lambda context: LifecycleAdapterOutcome(False, "temporary", True))
        adapter.supports_idempotency = False
        result = self.execute(adapter, plan=plan, authorization=self.authorize(plan),
                              retry_policy=RetryPolicy(max_attempts=3))
        self.assertEqual(result.state, LifecycleState.FAILED)
        self.assertEqual(len(adapter.calls), 1)

    def test_default_retry_policy_is_one_attempt(self):
        plan = make_plan(idempotent=True)
        adapter = TestAdapter(lambda context: LifecycleAdapterOutcome(False, "temporary", True))
        result = self.execute(adapter, plan=plan, authorization=self.authorize(plan))
        self.assertEqual(len(adapter.calls), 1)
        self.assertEqual(result.state, LifecycleState.FAILED)

    def test_replay_of_authorization_is_rejected(self):
        decision = self.authorize()
        first = self.execute(TestAdapter(), authorization=decision)
        self.assertTrue(first.success)
        second = self.execute(TestAdapter(), authorization=decision)
        self.assertEqual(second.failure.code, ExecutionFailureCode.AUTHORIZATION_REPLAYED)
        self.assertEqual(second.state, LifecycleState.FAILED)

    def test_timeout_and_retry_policy_inputs_are_validated(self):
        for value in (True, 0, -1, float("inf"), float("nan")):
            result = self.execute(TestAdapter(), timeout_seconds=value)
            self.assertEqual(result.failure.code, ExecutionFailureCode.INVALID_TIMEOUT)
        for policy in (RetryPolicy(True), RetryPolicy(6), RetryPolicy(2, float("inf"))):
            result = self.execute(TestAdapter(), retry_policy=policy)
            self.assertEqual(result.failure.code, ExecutionFailureCode.INVALID_RETRY_POLICY)

    def test_malformed_plan_idempotency_flag_fails_closed(self):
        altered_step = dataclasses.replace(self.plan.steps[0], idempotent="true")
        altered = dataclasses.replace(self.plan, steps=(altered_step,))
        adapter = TestAdapter()
        result = self.execute(adapter, plan=altered)
        self.assertEqual(result.failure.code, ExecutionFailureCode.INVALID_PLAN)
        self.assertEqual(adapter.calls, [])

    def test_idempotency_declaration_is_part_of_plan_integrity(self):
        non_idempotent = make_plan(idempotent=False)
        idempotent = make_plan(idempotent=True)
        self.assertNotEqual(non_idempotent.plan_id, idempotent.plan_id)

    def test_descriptor_rejects_non_boolean_idempotency_declaration(self):
        raw = descriptor(idempotent="yes")
        with self.assertRaises(ValueError):
            CapabilityDescriptor.from_mapping(raw, source_id="tests")

    def test_invalid_authorization_never_invokes_lifecycle_adapter(self):
        adapter = TestAdapter()
        decision = self.authorize()
        forged = dataclasses.replace(decision, signature="0" * 64)
        result = self.execute(adapter, authorization=forged)
        self.assertEqual(result.failure.code, ExecutionFailureCode.AUTHORIZATION_INVALID)
        self.assertEqual(adapter.calls, [])

    def test_terminal_state_cannot_transition(self):
        machine = _StateMachine(time.monotonic())
        machine.transition(LifecycleState.FAILED, "failed", None, 0, time.monotonic())
        with self.assertRaises(ValueError):
            machine.transition(LifecycleState.RUNNING, "restart", None, 0, time.monotonic())

    def test_partial_completion_is_preserved_and_sensitive_data_is_redacted(self):
        plan = make_plan(dependency=True)
        class FailRoot(TestAdapter):
            def invoke(self, key, inputs, context):
                self.calls.append((key, tuple(sorted(inputs)), context.attempt, context.idempotency_key))
                if len(self.calls) == 2:
                    raise RuntimeError("private-secret")
                return LifecycleAdapterOutcome(True, "dependency completed")
        adapter = FailRoot()
        result = self.execute(adapter, plan=plan, authorization=self.authorize(plan))
        self.assertEqual(result.state, LifecycleState.FAILED)
        self.assertEqual(len(result.steps), 2)
        self.assertEqual(result.steps[0].status.value, "SUCCESS")
        self.assertEqual(result.steps[1].status.value, "FAILED")
        self.assertNotIn("private-secret", repr(result))
        self.assertNotIn("sensitive prompt", repr(result))
        self.assertNotIn(adapter.calls[0][3], repr(result))


if __name__ == "__main__":
    unittest.main()
