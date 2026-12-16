"""Regression tests for resilient global installation under Bash errexit."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class GlobalInstallReliabilityTests(unittest.TestCase):
    def test_existing_claude_files_do_not_control_block_exit_status(self):
        source = (ROOT / "bootstrap.sh").read_text(encoding="utf-8")
        start = source.index('if has_context claude; then', source.index('if [[ "$INSTALL_SCOPE" == global ]]'))
        end = source.index('\n    fi', start) + len('\n    fi')
        block = source[start:end]
        self.assertIn('if [[ ! -e "$CLAUDE_HOME/AGENTS.md" ]]; then', block)
        self.assertIn('if [[ -f "$REPO_DIR/CLAUDE.md" && ! -e "$CLAUDE_HOME/CLAUDE.md" ]]; then', block)
        self.assertNotIn(']] && cp', block)

    def test_existing_codex_agents_file_does_not_fail_global_install(self):
        source = (ROOT / "bootstrap.sh").read_text(encoding="utf-8")
        start = source.index('if has_context codex; then', source.index('if [[ "$INSTALL_SCOPE" == global ]]'))
        end = source.index('\n    fi', start) + len('\n    fi')
        block = source[start:end]
        self.assertIn('if [[ ! -e "$CODEX_HOME/AGENTS.md" ]]; then', block)
        self.assertNotIn(']] && cp', block)

    def test_global_unix_ci_seeds_and_checks_existing_user_files(self):
        workflow = (ROOT / ".github/workflows/platform-smoke.yml").read_text(encoding="utf-8")
        self.assertIn("user-owned claude agents", workflow)
        self.assertIn("user-owned claude instructions", workflow)
        self.assertIn("user-owned codex agents", workflow)
        self.assertIn("user-owned opencode agents", workflow)
        self.assertIn("grep -qx 'user-owned codex agents'", workflow)


if __name__ == "__main__":
    unittest.main()
