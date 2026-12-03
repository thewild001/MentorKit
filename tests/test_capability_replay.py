from __future__ import annotations

import tempfile
import threading
import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_CAPABILITIES = ROOT / ".mentorkit" / "capabilities" / "runtime"
if str(RUNTIME_CAPABILITIES) not in sys.path:
    sys.path.insert(0, str(RUNTIME_CAPABILITIES))

from capabilities import HMACAuthorizationAuthority
from capabilities.replay import DurableHMACAuthorizationVerifier, SQLiteAuthorizationClaimStore
from test_capability_execution import make_plan


class DurableAuthorizationReplayTests(unittest.TestCase):
    def setUp(self):
        self.plan = make_plan()
        self.key = b"durable-replay-test-key-material-32-bytes-minimum"
        self.authority = HMACAuthorizationAuthority(self.key)

    def decision(self):
        return self.authority.issue(
            self.plan,
            principal="test-user",
            policy_version="test-policy-v1",
            approval_reference="ODD-test-scope",
            issued_at=1000,
            ttl_seconds=120,
        )

    def test_claim_survives_verifier_recreation(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "claims.sqlite3"
            decision = self.decision()
            with SQLiteAuthorizationClaimStore(database) as store:
                verifier = DurableHMACAuthorizationVerifier(
                    self.key, store, broker_instance_id="broker-test"
                )
                self.assertIsNone(verifier.verify_and_consume(decision, self.plan, now=1010))
            with SQLiteAuthorizationClaimStore(database) as store:
                verifier = DurableHMACAuthorizationVerifier(
                    self.key, store, broker_instance_id="broker-test"
                )
                failure = verifier.verify_and_consume(decision, self.plan, now=1011)
                self.assertEqual(failure.code.value, "AUTHORIZATION_REPLAYED")

    def test_different_broker_key_rejects_old_decision_after_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "claims.sqlite3"
            decision = self.decision()
            with SQLiteAuthorizationClaimStore(database) as store:
                verifier = DurableHMACAuthorizationVerifier(
                    self.key, store, broker_instance_id="broker-before-restart"
                )
                self.assertIsNone(verifier.verify_and_consume(decision, self.plan, now=1010))
            with SQLiteAuthorizationClaimStore(database) as store:
                verifier = DurableHMACAuthorizationVerifier(
                    b"rotated-broker-key-material-at-least-32-bytes",
                    store,
                    broker_instance_id="broker-after-restart",
                )
                failure = verifier.verify_and_consume(decision, self.plan, now=1011)
                self.assertEqual(failure.code.value, "AUTHORIZATION_INVALID")

    def test_claim_store_rejects_duplicate_decision_or_nonce(self):
        with tempfile.TemporaryDirectory() as directory:
            with SQLiteAuthorizationClaimStore(Path(directory) / "claims.sqlite3") as store:
                self.assertTrue(store.claim(
                    "decision-1", "nonce-1", broker_instance_id="broker",
                    claimed_at=10, expires_at=20,
                ))
                self.assertFalse(store.claim(
                    "decision-1", "nonce-2", broker_instance_id="broker",
                    claimed_at=11, expires_at=21,
                ))
                self.assertFalse(store.claim(
                    "decision-2", "nonce-1", broker_instance_id="broker",
                    claimed_at=11, expires_at=21,
                ))

    def test_concurrent_claims_have_exactly_one_winner(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "claims.sqlite3"
            barrier = threading.Barrier(2)
            results = []
            errors = []

            def contender():
                try:
                    with SQLiteAuthorizationClaimStore(database) as store:
                        barrier.wait(timeout=5)
                        results.append(store.claim(
                            "shared-decision", "shared-nonce",
                            broker_instance_id="broker",
                            claimed_at=10, expires_at=20,
                        ))
                except Exception as exc:
                    errors.append(exc)

            workers = [threading.Thread(target=contender) for _ in range(2)]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join(timeout=10)
            self.assertFalse(errors)
            self.assertEqual(sorted(results), [False, True])

    def test_symlink_database_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.sqlite3"
            link = root / "link.sqlite3"
            target.touch()
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable on this platform")
            with self.assertRaisesRegex(ValueError, "cannot be a symlink"):
                SQLiteAuthorizationClaimStore(link)

    def test_in_memory_database_is_rejected(self):
        with self.assertRaises(ValueError):
            SQLiteAuthorizationClaimStore(":memory:")


if __name__ == "__main__":
    unittest.main()
