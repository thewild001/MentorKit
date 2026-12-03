"""Resolution, dependency, input-schema, and trusted-entrypoint tests."""
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".mentorkit"))
sys.path.insert(1, str(Path(__file__).resolve().parents[1]))

from capabilities import (
    CapabilityDescriptor,
    CapabilityResolver,
    DependencySpec,
    DiscoveryProvider,
    DiscoveryStatus,
    EntrypointRef,
    InputSpec,
    ResolutionCode,
    SelectionRequest,
    StaticCapabilitySource,
    TrustedEntrypointRegistry,
)


def raw_descriptor(identifier, **overrides):
    data = {
        "id": identifier,
        "name": identifier.split(":")[-1].replace("-", " ").title(),
        "version": "1.0.0",
        "description": "A test capability used for resolution",
        "kind": "workflow",
        "entrypoint": {"adapter": "test-adapter", "key": identifier.split(":")[-1]},
    }
    data.update(overrides)
    return data


def build_inventory(*descriptors):
    return DiscoveryProvider([StaticCapabilitySource("tests", descriptors)]).discover().inventory


def trusted(*keys):
    return TrustedEntrypointRegistry({"test-adapter": keys})


class CapabilityResolutionTests(unittest.TestCase):
    def setUp(self):
        self.resolver = CapabilityResolver()

    def test_resolves_exact_dependency_graph_and_normalizes_defaults(self):
        dependency = raw_descriptor("tests:dependency", version="1.4.2")
        root = raw_descriptor(
            "tests:root",
            dependencies=[{"id": "tests:dependency", "version": ">=1.2.0,<2.0.0"}],
            inputs=[
                {"name": "prompt", "type": "string", "required": True, "min_length": 2},
                {"name": "mode", "type": "string", "required": False, "default": "safe", "enum": ["safe", "strict"]},
                {"name": "retries", "type": "integer", "required": False, "default": 2, "minimum": 0, "maximum": 5},
            ],
            permissions=["repository.read"],
            effects=["read-only"],
        )
        inventory = build_inventory(root, dependency)
        selected = next(item for item in inventory.descriptors if item.id == "tests:root")
        result = self.resolver.resolve(
            inventory, selected,
            inputs_by_capability={"tests:root": {"prompt": "inspect"}},
            entrypoints=trusted("root", "dependency"),
        )
        self.assertTrue(result.success)
        self.assertEqual([step.capability_id for step in result.plan.steps], ["tests:dependency", "tests:root"])
        resolved_root = result.plan.steps[-1]
        self.assertEqual(dict(resolved_root.inputs), {"mode": "safe", "prompt": "inspect", "retries": 2})
        self.assertEqual(resolved_root.permissions, ("repository.read",))
        self.assertEqual(resolved_root.effects, ("read-only",))
        self.assertEqual(result.plan.snapshot_id, inventory.snapshot_id)

    def test_legacy_required_inputs_remain_supported(self):
        inventory = build_inventory(raw_descriptor("tests:legacy", required_inputs=["diff"]))
        selected = inventory.descriptors[0]
        result = self.resolver.resolve(
            inventory, selected, inputs_by_capability={"tests:legacy": {"diff": "patch"}},
            entrypoints=trusted("legacy"),
        )
        self.assertTrue(result.success)
        self.assertEqual(dict(result.plan.steps[0].inputs), {"diff": "patch"})

    def test_missing_required_input_fails_closed(self):
        inventory = build_inventory(raw_descriptor(
            "tests:root", inputs=[{"name": "prompt", "type": "string"}]
        ))
        result = self.resolver.resolve(inventory, inventory.descriptors[0], entrypoints=trusted("root"))
        self.assertEqual(result.failure.code, ResolutionCode.MISSING_INPUT)

    def test_boolean_is_not_accepted_as_integer(self):
        inventory = build_inventory(raw_descriptor(
            "tests:root", inputs=[{"name": "count", "type": "integer"}]
        ))
        result = self.resolver.resolve(
            inventory, inventory.descriptors[0],
            inputs_by_capability={"tests:root": {"count": True}},
            entrypoints=trusted("root"),
        )
        self.assertEqual(result.failure.code, ResolutionCode.INVALID_INPUT)

    def test_unknown_input_is_rejected(self):
        inventory = build_inventory(raw_descriptor("tests:root"))
        result = self.resolver.resolve(
            inventory, inventory.descriptors[0],
            inputs_by_capability={"tests:root": {"shell": "echo unsafe"}},
            entrypoints=trusted("root"),
        )
        self.assertEqual(result.failure.code, ResolutionCode.UNKNOWN_INPUT)

    def test_input_enum_and_bounds_are_enforced(self):
        inventory = build_inventory(raw_descriptor(
            "tests:root",
            inputs=[
                {"name": "mode", "type": "string", "enum": ["safe", "strict"]},
                {"name": "count", "type": "integer", "minimum": 1, "maximum": 4},
            ],
        ))
        for values in ({"mode": "unsafe", "count": 2}, {"mode": "safe", "count": 5}):
            result = self.resolver.resolve(
                inventory, inventory.descriptors[0],
                inputs_by_capability={"tests:root": values}, entrypoints=trusted("root"),
            )
            self.assertEqual(result.failure.code, ResolutionCode.INVALID_INPUT)

    def test_schema_default_must_satisfy_declared_bounds(self):
        with self.assertRaisesRegex(ValueError, "default"):
            CapabilityDescriptor.from_mapping(raw_descriptor(
                "tests:bad", inputs=[{"name": "count", "type": "integer", "default": 9, "maximum": 5}]
            ), source_id="tests")

    def test_explicit_null_input_payload_is_invalid(self):
        inventory = build_inventory(raw_descriptor("tests:root"))
        result = self.resolver.resolve(
            inventory, inventory.descriptors[0],
            inputs_by_capability={"tests:root": None},
            entrypoints=trusted("root"),
        )
        self.assertEqual(result.failure.code, ResolutionCode.INVALID_INPUT)

    def test_input_schema_names_are_case_normalized(self):
        inventory = build_inventory(raw_descriptor(
            "tests:root", inputs=[{"name": "Prompt", "type": "string"}]
        ))
        result = self.resolver.resolve(
            inventory, inventory.descriptors[0],
            inputs_by_capability={"tests:root": {"prompt": "hello"}},
            entrypoints=trusted("root"),
        )
        self.assertTrue(result.success)

    def test_descriptor_rejects_invalid_schema_defaults_and_types(self):
        with self.assertRaisesRegex(ValueError, "default"):
            CapabilityDescriptor.from_mapping(raw_descriptor(
                "tests:bad", inputs=[{"name": "count", "type": "integer", "default": True}]
            ), source_id="tests")
        with self.assertRaisesRegex(ValueError, "bounds"):
            CapabilityDescriptor.from_mapping(raw_descriptor(
                "tests:bad", inputs=[{"name": "text", "type": "string", "minimum": 1}]
            ), source_id="tests")

    def test_missing_dependency_is_reported(self):
        inventory = build_inventory(raw_descriptor(
            "tests:root", dependencies=[{"id": "tests:missing", "version": ">=1.0.0"}]
        ))
        result = self.resolver.resolve(inventory, inventory.descriptors[0], entrypoints=trusted("root"))
        self.assertEqual(result.failure.code, ResolutionCode.DEPENDENCY_NOT_FOUND)

    def test_incompatible_dependency_version_is_reported(self):
        inventory = build_inventory(
            raw_descriptor("tests:root", dependencies=[{"id": "tests:dep", "version": ">=2.0.0,<3.0.0"}]),
            raw_descriptor("tests:dep", version="1.9.9"),
        )
        selected = next(item for item in inventory.descriptors if item.id == "tests:root")
        result = self.resolver.resolve(inventory, selected, entrypoints=trusted("root", "dep"))
        self.assertEqual(result.failure.code, ResolutionCode.INCOMPATIBLE_VERSION)

    def test_exact_dependency_version_is_supported(self):
        inventory = build_inventory(
            raw_descriptor("tests:root", dependencies=[{"id": "tests:dep", "version": "1.4.2"}]),
            raw_descriptor("tests:dep", version="1.4.2"),
        )
        selected = next(item for item in inventory.descriptors if item.id == "tests:root")
        result = self.resolver.resolve(inventory, selected, entrypoints=trusted("root", "dep"))
        self.assertTrue(result.success)

    def test_invalid_constraint_is_reported_even_after_a_non_matching_clause(self):
        inventory = build_inventory(
            raw_descriptor("tests:root", dependencies=[{"id": "tests:dep", "version": ">=2.0.0,latest"}]),
            raw_descriptor("tests:dep", version="1.0.0"),
        )
        selected = next(item for item in inventory.descriptors if item.id == "tests:root")
        result = self.resolver.resolve(inventory, selected, entrypoints=trusted("root", "dep"))
        self.assertEqual(result.failure.code, ResolutionCode.INVALID_CONSTRAINT)

    def test_invalid_dependency_constraint_is_reported(self):
        inventory = build_inventory(
            raw_descriptor("tests:root", dependencies=[{"id": "tests:dep", "version": "latest"}]),
            raw_descriptor("tests:dep"),
        )
        selected = next(item for item in inventory.descriptors if item.id == "tests:root")
        result = self.resolver.resolve(inventory, selected, entrypoints=trusted("root", "dep"))
        self.assertEqual(result.failure.code, ResolutionCode.INVALID_CONSTRAINT)

    def test_cycle_is_detected(self):
        inventory = build_inventory(
            raw_descriptor("tests:a", dependencies=[{"id": "tests:b", "version": ">=1.0.0"}]),
            raw_descriptor("tests:b", dependencies=[{"id": "tests:a", "version": ">=1.0.0"}]),
        )
        selected = next(item for item in inventory.descriptors if item.id == "tests:a")
        result = self.resolver.resolve(inventory, selected, entrypoints=trusted("a", "b"))
        self.assertEqual(result.failure.code, ResolutionCode.DEPENDENCY_CYCLE)

    def test_self_dependency_cycle_is_detected(self):
        inventory = build_inventory(raw_descriptor(
            "tests:self", dependencies=[{"id": "tests:self", "version": ">=1.0.0"}]
        ))
        result = self.resolver.resolve(inventory, inventory.descriptors[0], entrypoints=trusted("self"))
        self.assertEqual(result.failure.code, ResolutionCode.DEPENDENCY_CYCLE)

    def test_diamond_dependency_is_resolved_once_in_stable_order(self):
        inventory = build_inventory(
            raw_descriptor("tests:root", dependencies=[
                {"id": "tests:c", "version": ">=1.0.0"}, {"id": "tests:b", "version": ">=1.0.0"}
            ]),
            raw_descriptor("tests:b", dependencies=[{"id": "tests:d", "version": ">=1.0.0"}]),
            raw_descriptor("tests:c", dependencies=[{"id": "tests:d", "version": ">=1.0.0"}]),
            raw_descriptor("tests:d"),
        )
        selected = next(item for item in inventory.descriptors if item.id == "tests:root")
        result = self.resolver.resolve(inventory, selected, entrypoints=trusted("root", "b", "c", "d"))
        self.assertTrue(result.success)
        self.assertEqual(
            [step.capability_id for step in result.plan.steps],
            ["tests:d", "tests:b", "tests:c", "tests:root"],
        )

    def test_partial_inventory_is_not_resolvable(self):
        inventory = DiscoveryProvider([StaticCapabilitySource("tests", [
            raw_descriptor("tests:root")
        ]), type("Broken", (), {"source_id": "broken", "list_descriptors": lambda self: (_ for _ in ()).throw(RuntimeError())})()]).discover().inventory
        self.assertEqual(inventory.status, DiscoveryStatus.PARTIAL)
        selected = next(item for item in inventory.descriptors if item.id == "tests:root")
        result = self.resolver.resolve(inventory, selected, entrypoints=trusted("root"))
        self.assertEqual(result.failure.code, ResolutionCode.INVENTORY_INCOMPLETE)

    def test_forged_or_stale_selected_descriptor_is_rejected(self):
        inventory = build_inventory(raw_descriptor("tests:root"))
        forged = CapabilityDescriptor.from_mapping(
            raw_descriptor("tests:root", description="substituted descriptor"), source_id="tests"
        )
        result = self.resolver.resolve(inventory, forged, entrypoints=trusted("root"))
        self.assertEqual(result.failure.code, ResolutionCode.STALE_SELECTION)

    def test_untrusted_and_missing_entrypoints_fail_closed(self):
        inventory = build_inventory(raw_descriptor("tests:root"))
        selected = inventory.descriptors[0]
        denied = self.resolver.resolve(inventory, selected, entrypoints=trusted("other"))
        self.assertEqual(denied.failure.code, ResolutionCode.ENTRYPOINT_UNTRUSTED)
        no_ref = build_inventory(raw_descriptor("tests:no-entry", entrypoint=None))
        missing = self.resolver.resolve(no_ref, no_ref.descriptors[0], entrypoints=trusted())
        self.assertEqual(missing.failure.code, ResolutionCode.ENTRYPOINT_MISSING)

    def test_registry_rejects_callable_targets(self):
        invoked = []
        with self.assertRaisesRegex(ValueError, "safe identifiers"):
            TrustedEntrypointRegistry({"test-adapter": [lambda: invoked.append(True)]})
        self.assertEqual(invoked, [])

    def test_arbitrary_commands_and_paths_are_rejected_as_entrypoints(self):
        for key in ("../run.sh", "https://example.test", "echo hello"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                CapabilityDescriptor.from_mapping(
                    raw_descriptor("tests:unsafe", entrypoint={"adapter": "test-adapter", "key": key}),
                    source_id="tests",
                )

    def test_plan_is_immutable_and_deterministic(self):
        inventory = build_inventory(raw_descriptor("tests:root"))
        selected = inventory.descriptors[0]
        first = self.resolver.resolve(inventory, selected, entrypoints=trusted("root"))
        second = self.resolver.resolve(inventory, selected, entrypoints=trusted("root"))
        self.assertEqual(first.plan, second.plan)
        self.assertEqual(first.plan.plan_id, second.plan.plan_id)
        with self.assertRaises((AttributeError, TypeError)):
            first.plan.root_id = "tests:other"
        with self.assertRaises((AttributeError, TypeError)):
            first.plan.steps[0].capability_id = "tests:other"


if __name__ == "__main__":
    unittest.main()
