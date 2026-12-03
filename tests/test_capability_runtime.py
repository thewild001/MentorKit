from __future__ import annotations

import io
import json
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_CAPABILITIES = ROOT / ".mentorkit" / "capabilities" / "runtime"
if str(RUNTIME_CAPABILITIES) not in sys.path:
    sys.path.insert(0, str(RUNTIME_CAPABILITIES))

from capabilities import (
    CapabilityMCPServer,
    CapabilityRuntimeAdapter,
    DirectoryCapabilitySource,
    OpenCodeCapabilityBridge,
    StaticCapabilitySource,
    TrustedEntrypointRegistry,
)


def descriptor(**overrides):
    value = {
        "id": "tests:review",
        "name": "Code review",
        "version": "1.0.0",
        "description": "Review source changes and identify quality issues",
        "kind": "workflow",
        "tags": ["review", "quality"],
        "runtimes": ["opencode"],
        "inputs": [{"name": "diff", "type": "string", "required": True, "default": "do-not-leak"}],
        "entrypoint": {"adapter": "test-adapter", "key": "review"},
        "permissions": ["repository.read"],
        "effects": ["read-only"],
        "metadata": {"secret": "must-not-leak"},
    }
    value.update(overrides)
    return value


def bridge_for(*descriptors):
    source = StaticCapabilitySource("tests", descriptors)
    return OpenCodeCapabilityBridge(
        [source],
        entrypoints=TrustedEntrypointRegistry({"test-adapter": ["review"]}),
    )


class BrokenSource:
    source_id = "broken"

    def list_descriptors(self):
        raise RuntimeError("private source details must not escape")


class OpenCodeInstallerConfigurationTests(unittest.TestCase):
    def _helper(self):
        path = ROOT / ".opencode" / "mentorkit.py"
        spec = importlib.util.spec_from_file_location("mentorkit_installer_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_capability_mcp_merge_preserves_other_servers_and_custom_environment(self):
        helper = self._helper()
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "opencode.json"
            original = {
                "model": "keep-this",
                "mcp": {
                    "codebase-memory-mcp": {"command": ["cbm"]},
                    "another-server": {"command": ["other"]},
                    "mentorkit-capabilities": {
                        "environment": {
                            "MENTORKIT_CAPABILITY_ENTRYPOINTS": "{\"trusted\":[\"run\"]}",
                            "CUSTOM_VALUE": "preserve",
                        }
                    },
                },
            }
            config.write_text(json.dumps(original), encoding="utf-8")
            entry = {
                "type": "local",
                "command": ["python", "capabilities_mcp.py"],
                "environment": {
                    "MENTORKIT_CAPABILITY_CATALOG": ".mentorkit/capabilities/catalog",
                    "MENTORKIT_CAPABILITY_ENTRYPOINTS": "{}",
                },
                "enabled": True,
            }
            status, _ = helper._merge_capabilities_mcp(config, entry)
            self.assertEqual(status, "ok")
            result = json.loads(config.read_text(encoding="utf-8"))
            self.assertEqual(result["model"], "keep-this")
            self.assertEqual(result["mcp"]["codebase-memory-mcp"], {"command": ["cbm"]})
            self.assertEqual(result["mcp"]["another-server"], {"command": ["other"]})
            env = result["mcp"]["mentorkit-capabilities"]["environment"]
            self.assertEqual(env["MENTORKIT_CAPABILITY_ENTRYPOINTS"], "{\"trusted\":[\"run\"]}")
            self.assertEqual(env["CUSTOM_VALUE"], "preserve")
            self.assertEqual(result["mcp"]["mentorkit-capabilities"]["command"],
                             ["python", "capabilities_mcp.py"])

    def test_invalid_opencode_json_is_not_overwritten(self):
        helper = self._helper()
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "opencode.json"
            config.write_text("{invalid", encoding="utf-8")
            status, _ = helper._merge_capabilities_mcp(config, {
                "environment": {}, "command": ["python"], "type": "local"
            })
            self.assertEqual(status, "error")
            self.assertEqual(config.read_text(encoding="utf-8"), "{invalid")


class DirectoryCapabilitySourceTests(unittest.TestCase):
    def test_reads_only_explicit_top_level_json_descriptors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "review.json").write_text(json.dumps(descriptor()), encoding="utf-8")
            (root / "nested").mkdir()
            (root / "nested" / "ignored.json").write_text("{}", encoding="utf-8")
            source = DirectoryCapabilitySource(root)
            items = source.list_descriptors()
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["id"], "tests:review")

    def test_rejects_symlink_catalog_entries(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory)
            target = Path(outside) / "review.json"
            target.write_text(json.dumps(descriptor()), encoding="utf-8")
            try:
                (root / "review.json").symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable on this platform")
            with self.assertRaisesRegex(ValueError, "non-symlink"):
                DirectoryCapabilitySource(root).list_descriptors()

    def test_rejects_oversized_or_non_object_descriptor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "bad.json").write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "JSON object"):
                DirectoryCapabilitySource(root).list_descriptors()


class OpenCodeCapabilityBridgeTests(unittest.TestCase):
    def test_read_only_runtime_import_does_not_load_execution_authority(self):
        script = (
            "import sys; from pathlib import Path; "
            "sys.path.insert(0, str((Path.cwd() / '.mentorkit' / 'capabilities' / 'runtime').resolve())); "
            "import capabilities.runtime; "
            "assert 'capabilities.execution' not in sys.modules; "
            "assert 'capabilities.lifecycle' not in sys.modules; "
            "assert 'capabilities.evidence' not in sys.modules; "
            "assert 'capabilities.replay' not in sys.modules; "
            "assert 'capabilities.approval' not in sys.modules; "
            "assert 'capabilities.approval_cli' not in sys.modules; "
            "assert 'capabilities.approval_store' not in sys.modules; "
            "assert 'capabilities.broker' not in sys.modules; "
            "assert 'capabilities.approve' not in sys.modules"
        )
        completed = subprocess.run(
            [sys.executable, "-c", script],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_discovery_returns_snapshot_and_redacts_defaults_and_metadata(self):
        bridge = bridge_for(descriptor())
        self.assertIsInstance(bridge, CapabilityRuntimeAdapter)
        result = bridge.discover()
        self.assertEqual(result["status"], "SUCCESS")
        self.assertTrue(result["complete"])
        view = result["capabilities"][0]
        self.assertNotIn("metadata", view)
        self.assertNotIn("default", view["inputs"][0])
        self.assertNotIn("must-not-leak", json.dumps(result))

    def test_selection_is_pinned_to_snapshot_and_deterministic(self):
        bridge = bridge_for(descriptor())
        inventory = bridge.discover()
        args = {"snapshot_id": inventory["snapshot_id"], "query": "review quality",
                "available_inputs": ["diff"]}
        first = bridge.select(args)
        second = bridge.select(args)
        self.assertEqual(first, second)
        self.assertEqual(first["candidates"][0]["descriptor"]["id"], "tests:review")

    def test_selection_rejects_unknown_snapshot_and_unbounded_inputs(self):
        bridge = bridge_for(descriptor())
        with self.assertRaisesRegex(ValueError, "unknown or expired"):
            bridge.select({"snapshot_id": "0" * 64, "query": "review"})
        inventory = bridge.discover()
        with self.assertRaisesRegex(ValueError, "at most 50"):
            bridge.select({"snapshot_id": inventory["snapshot_id"], "query": "review",
                           "available_inputs": ["x"] * 51})
        with self.assertRaisesRegex(ValueError, "unsupported fields"):
            bridge.select({"snapshot_id": inventory["snapshot_id"], "query": "review",
                           "runtime": "claude", "platform": "linux"})

    def test_resolution_is_non_executable_and_does_not_echo_input_values(self):
        bridge = bridge_for(descriptor())
        inventory = bridge.discover()
        result = bridge.resolve({
            "snapshot_id": inventory["snapshot_id"],
            "capability_id": "tests:review",
            "inputs": {"diff": "private-diff-content"},
        })
        self.assertTrue(result["success"])
        self.assertFalse(result["authorized"])
        self.assertFalse(result["executable"])
        self.assertEqual(result["steps"][0]["input_names"], ["diff"])
        self.assertNotIn("private-diff-content", json.dumps(result))
        self.assertFalse(hasattr(bridge, "execute"))
        self.assertFalse(hasattr(bridge, "authorize"))

    def test_partial_inventory_cannot_be_resolved(self):
        bridge = OpenCodeCapabilityBridge(
            [
                StaticCapabilitySource("tests", [descriptor()]),
                BrokenSource(),
            ],
            entrypoints=TrustedEntrypointRegistry({"test-adapter": ["review"]}),
        )
        inventory = bridge.discover()
        self.assertEqual(inventory["status"], "PARTIAL")
        result = bridge.resolve({
            "snapshot_id": inventory["snapshot_id"],
            "capability_id": "tests:review",
            "inputs": {"diff": "diff"},
        })
        self.assertFalse(result["success"])
        self.assertEqual(result["failure"]["code"], "INVENTORY_INCOMPLETE")

    def test_invalid_typed_input_is_rejected_by_resolver(self):
        bridge = bridge_for(descriptor())
        inventory = bridge.discover()
        result = bridge.resolve({
            "snapshot_id": inventory["snapshot_id"],
            "capability_id": "tests:review",
            "inputs": {"diff": 123},
        })
        self.assertFalse(result["success"])
        self.assertEqual(result["failure"]["code"], "INVALID_INPUT")

    def test_dependency_inputs_are_scoped_by_capability_id(self):
        dependency = {
            "id": "tests:dependency",
            "name": "Dependency",
            "version": "1.0.0",
            "description": "A prerequisite capability",
            "kind": "tool",
            "inputs": [{"name": "token", "type": "string", "required": True}],
            "entrypoint": {"adapter": "test-adapter", "key": "dependency"},
        }
        root = descriptor(dependencies=[{"id": "tests:dependency", "version": "1.0.0"}])
        bridge = OpenCodeCapabilityBridge(
            [StaticCapabilitySource("tests", [root, dependency])],
            entrypoints=TrustedEntrypointRegistry({"test-adapter": ["review", "dependency"]}),
        )
        inventory = bridge.discover()
        result = bridge.resolve({
            "snapshot_id": inventory["snapshot_id"],
            "capability_id": "tests:review",
            "inputs_by_capability": {
                "tests:review": {"diff": "private-root-diff"},
                "tests:dependency": {"token": "private-dependency-token"},
            },
        })
        self.assertTrue(result["success"])
        self.assertEqual(
            [step["capability_id"] for step in result["steps"]],
            ["tests:dependency", "tests:review"],
        )
        rendered = json.dumps(result)
        self.assertNotIn("private-root-diff", rendered)
        self.assertNotIn("private-dependency-token", rendered)

    def test_resolution_fails_closed_for_untrusted_entrypoint(self):
        bridge = OpenCodeCapabilityBridge(
            [StaticCapabilitySource("tests", [descriptor()])],
            entrypoints=TrustedEntrypointRegistry({}),
        )
        inventory = bridge.discover()
        result = bridge.resolve({
            "snapshot_id": inventory["snapshot_id"],
            "capability_id": "tests:review",
            "inputs": {"diff": "diff"},
        })
        self.assertFalse(result["success"])
        self.assertEqual(result["failure"]["code"], "ENTRYPOINT_UNTRUSTED")

    def test_resolution_rejects_oversized_and_non_json_inputs(self):
        bridge = bridge_for(descriptor())
        inventory = bridge.discover()
        args = {"snapshot_id": inventory["snapshot_id"], "capability_id": "tests:review"}
        with self.assertRaisesRegex(ValueError, "maximum payload"):
            bridge.resolve({**args, "inputs": {"diff": "x" * 17000}})
        with self.assertRaisesRegex(ValueError, "JSON scalar"):
            bridge.resolve({**args, "inputs": {"diff": object()}})

    def test_old_snapshot_is_evicted(self):
        source = StaticCapabilitySource("tests", [descriptor()])
        bridge = OpenCodeCapabilityBridge(
            [source], entrypoints=TrustedEntrypointRegistry({"test-adapter": ["review"]})
        )
        first = bridge.discover()["snapshot_id"]
        for index in range(bridge.MAX_SNAPSHOTS):
            source._descriptors = (descriptor(name=f"Code review {index}"),)
            bridge.discover()
        with self.assertRaisesRegex(ValueError, "unknown or expired"):
            bridge.resolve({"snapshot_id": first, "capability_id": "tests:review"})


class CapabilityMCPServerTests(unittest.TestCase):
    def setUp(self):
        self.bridge = bridge_for(descriptor())
        self.server = CapabilityMCPServer(self.bridge)

    def test_initialize_and_tools_list_advertise_only_read_only_tools(self):
        init = self.server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2024-11-05"},
        })
        self.assertEqual(init["result"]["protocolVersion"], "2024-11-05")
        listed = self.server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {tool["name"] for tool in listed["result"]["tools"]}
        self.assertEqual(names, {
            "capabilities_discover", "capabilities_select", "capabilities_resolve"
        })
        self.assertFalse(any("execute" in name or "authorize" in name for name in names))

    def test_tools_call_discovery_and_selection(self):
        discovered = self.server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "capabilities_discover", "arguments": {}},
        })
        payload = json.loads(discovered["result"]["content"][0]["text"])
        selected = self.server.handle({
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "capabilities_select", "arguments": {
                "snapshot_id": payload["snapshot_id"], "query": "review",
                "available_inputs": ["diff"],
            }},
        })
        result = json.loads(selected["result"]["content"][0]["text"])
        self.assertEqual(result["candidates"][0]["descriptor"]["id"], "tests:review")

    def test_unknown_tool_is_rejected(self):
        result = self.server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "capabilities_execute", "arguments": {}},
        })
        self.assertEqual(result["error"]["code"], -32602)

    def test_notifications_have_no_response(self):
        self.assertIsNone(self.server.handle({
            "jsonrpc": "2.0", "method": "notifications/initialized"
        }))

    def test_stdio_round_trip(self):
        incoming = b"".join(
            (json.dumps(message) + "\n").encode("utf-8")
            for message in (
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            )
        )
        output = io.BytesIO()
        self.server.serve(io.BytesIO(incoming), output)
        replies = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual([item["id"] for item in replies], [1, 2])

    def test_invalid_json_returns_parse_error(self):
        output = io.BytesIO()
        self.server.serve(io.BytesIO(b"{broken}\n"), output)
        response = json.loads(output.getvalue().splitlines()[0])
        self.assertEqual(response["error"]["code"], -32700)


if __name__ == "__main__":
    unittest.main()
