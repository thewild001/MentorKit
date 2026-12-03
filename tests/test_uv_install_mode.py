"""Regression tests for MentorKit's uv installation link mode."""
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "mentorkit_installer", ROOT / ".opencode" / "mentorkit.py"
)
mentorkit = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = mentorkit
SPEC.loader.exec_module(mentorkit)


class InstallDepsLinkModeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.lock = root / "requirements.lock"
        self.lock.write_text("# test lock\\n", encoding="utf-8")
        self.runtime = root / ".mentorkit"
        self.lock_patch = patch.object(mentorkit, "LOCK", self.lock)
        self.runtime_patch = patch.object(mentorkit, "RUNTIME", self.runtime)
        self.lock_patch.start()
        self.runtime_patch.start()
        self.addCleanup(self.lock_patch.stop)
        self.addCleanup(self.runtime_patch.stop)

    def test_payload_paths_support_configured_global_directories(self):
        runtime = Path(self.tmp.name) / "user-mentorkit"
        opencode = Path(self.tmp.name) / "user-opencode"
        with patch.object(mentorkit, "RUNTIME", runtime), patch.object(mentorkit, "OPENCODE", opencode):
            self.assertEqual(
                mentorkit.payload_path(".mentorkit/odd/CONTRACT.md"),
                runtime / "odd/CONTRACT.md",
            )
            self.assertEqual(
                mentorkit.payload_path(".opencode/skills/mentorkit/SKILL.md"),
                opencode / "skills/mentorkit/SKILL.md",
            )

    @patch.object(mentorkit.subprocess, "run")
    def test_defaults_to_copy_when_user_did_not_configure_link_mode(self, run):
        original_parent_value = os.environ.get("UV_LINK_MODE")
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("UV_LINK_MODE", None)
            mentorkit.install_deps(Path("uv"), Path("python"))

        env = run.call_args.kwargs["env"]
        self.assertEqual(env["UV_LINK_MODE"], "copy")
        self.assertEqual(os.environ.get("UV_LINK_MODE"), original_parent_value)
        self.assertEqual(
            (self.runtime / "python-path.txt").read_text(encoding="utf-8"),
            "python",
        )

    @patch.object(mentorkit.subprocess, "run")
    def test_preserves_explicit_user_link_mode(self, run):
        original_parent_value = os.environ.get("UV_LINK_MODE")
        with patch.dict(os.environ, {"UV_LINK_MODE": "hardlink"}):
            mentorkit.install_deps(Path("uv"), Path("python"))

        self.assertEqual(run.call_args.kwargs["env"]["UV_LINK_MODE"], "hardlink")
        self.assertEqual(os.environ.get("UV_LINK_MODE"), original_parent_value)


if __name__ == "__main__":
    unittest.main()
