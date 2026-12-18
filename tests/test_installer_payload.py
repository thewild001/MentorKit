"""Ensure first-time installs deploy only the curated MentorKit runtime payload."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class InstallerPayloadTests(unittest.TestCase):
    def test_bash_installer_uses_curated_payload_instead_of_copying_repo_trees(self):
        source = (ROOT / "bootstrap.sh").read_text(encoding="utf-8")

        self.assertIn("copy_mentorkit_payload", source)
        self.assertIn("copy_opencode_payload", source)
        self.assertIn("copy_opencode_skills", source)
        self.assertNotIn('cp -R "$REPO_DIR/.mentorkit/." .mentorkit/', source)
        self.assertNotIn('cp -R "$REPO_DIR/.opencode" "./"', source)
        self.assertNotIn('cp "$REPO_DIR/Makefile" "./"', source)

    def test_bash_payload_keeps_runtime_and_excludes_maintainer_assets(self):
        source = (ROOT / "bootstrap.sh").read_text(encoding="utf-8")
        start = source.index("copy_mentorkit_payload() {")
        end = source.index("copy_opencode_skills() {", start)
        payload = source[start:end]

        for required in (
            "odd/CONTRACT.md",
            "odd/tasks/README.md",
            "odd/planning/templates/implementation-plan.md",
            "capabilities/runtime/capabilities",
            "capabilities/runtime/requirements-ui.txt",
            "skills",
        ):
            self.assertIn(required, payload)

        for excluded in (
            "SECURITY_GATE_MANUAL_TEST.md",
            "odd/tasks/premium-success-splash.md",
            "requirements.in",
            "mentorkit-archive-spec.sh",
            "mentorkit-init-constitution.sh",
        ):
            self.assertNotIn(excluded, payload)

        skill_start = source.index("copy_opencode_skills() {")
        skill_end = source.index("copy_opencode_payload() {", skill_start)
        skill_payload = source[skill_start:skill_end]
        for excluded in ("CREATION-LOG.md", "test-academic.md", "test-pressure-*.md", "find-polluter.sh"):
            self.assertIn(excluded, skill_payload)

    def test_powershell_installer_uses_the_same_curated_payload_policy(self):
        source = (ROOT / "bootstrap.ps1").read_text(encoding="utf-8")

        self.assertIn("Copy-MentorKitPayload", source)
        self.assertIn("Copy-OpenCodePayload", source)
        self.assertIn("Copy-OpenCodeSkills", source)
        self.assertIn("test-pressure-[^/]*\\.md", source)
        self.assertNotIn('"requirements.in"', source[source.index('foreach ($managedFile'):source.index("if ($selected -contains \"codex\")")])
        self.assertNotIn('Copy-Item (Join-Path $root.FullName ".opencode") "." -Recurse', source)
        self.assertNotIn('Copy-Item $make "." -Force', source)
        self.assertNotIn('Copy-TreeManaged (Join-Path $root.FullName ".mentorkit") $homeKit', source)

    def test_runtime_bootstrap_does_not_download_development_requirements_input(self):
        helper = (ROOT / ".opencode" / "mentorkit.py").read_text(encoding="utf-8")
        required = helper[helper.index("REQUIRED = ["):helper.index("\n]\n", helper.index("REQUIRED = ["))]

        self.assertIn(".opencode/requirements.lock", required)
        self.assertNotIn(".opencode/requirements.in", required)

    def test_ensure_files_never_downloads_maintainer_requirements_input(self):
        helper_path = ROOT / ".opencode" / "mentorkit.py"
        spec = importlib.util.spec_from_file_location("mentorkit_payload_guard_test", helper_path)
        helper = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = helper
        spec.loader.exec_module(helper)

        with (
            patch.object(helper, "REQUIRED", [".opencode/requirements.in"]),
            patch.object(helper, "payload_path", return_value=Path("/nonexistent/requirements.in")),
            patch.object(helper, "download") as download,
        ):
            helper.ensure_files()

        download.assert_not_called()

    def test_project_install_does_not_deploy_development_history(self):
        bash = (ROOT / "bootstrap.sh").read_text(encoding="utf-8")
        powershell = (ROOT / "bootstrap.ps1").read_text(encoding="utf-8")

        self.assertIn("odd/tasks/README.md", bash)
        self.assertIn('"odd/tasks/README.md"', powershell)
        self.assertNotIn("odd/tasks/*.md", bash)
        self.assertNotIn("Get-ChildItem.*odd/tasks", powershell)


if __name__ == "__main__":
    unittest.main()
