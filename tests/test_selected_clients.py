"""Manifest-aware MCP client selection tests."""
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "mentorkit_selected_clients_test", ROOT / ".opencode" / "mentorkit.py"
)
mentorkit = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = mentorkit
SPEC.loader.exec_module(mentorkit)


class SelectedClientsTests(unittest.TestCase):
    def test_uses_selected_contexts_from_manifest_after_new_shell(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp)
            (runtime / "install.json").write_text(
                json.dumps({"scope": "global", "contexts": ["opencode", "pi"]}),
                encoding="utf-8",
            )
            with patch.object(mentorkit, "RUNTIME", runtime), patch.dict(
                os.environ, {}, clear=False
            ):
                os.environ.pop("MENTORKIT_MCP_CLIENTS", None)
                self.assertEqual(mentorkit.selected_clients(), ["opencode"])

    def test_explicit_mcp_client_override_takes_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp)
            (runtime / "install.json").write_text(
                json.dumps({"scope": "global", "contexts": ["opencode"]}),
                encoding="utf-8",
            )
            with patch.object(mentorkit, "RUNTIME", runtime), patch.dict(
                os.environ, {"MENTORKIT_MCP_CLIENTS": "claude,cursor"}
            ):
                self.assertEqual(
                    mentorkit.selected_clients(), ["claude", "cursor"]
                )


if __name__ == "__main__":
    unittest.main()
