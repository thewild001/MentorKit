"""Regression checks for the native VS Code GitHub Copilot adapter."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class VSCodeAdapterTests(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_native_artifacts_exist_in_supported_locations(self):
        for relative in (
            ".github/copilot-instructions.md",
            ".github/agents/mentorkit.agent.md",
            ".github/skills/mentorkit/SKILL.md",
            ".mentorkit/skills/REGISTRY.md",
            ".mentorkit/odd/CONTRACT.md",
        ):
            with self.subTest(path=relative):
                self.assertTrue((ROOT / relative).is_file(), relative)

    def test_custom_agent_frontmatter_is_discoverable(self):
        content = self.read(".github/agents/mentorkit.agent.md")
        match = re.match(r"^---\\s*\\n(.*?)\\n---\\s*\\n", content, re.S)
        self.assertIsNotNone(match, "custom agent must start with YAML frontmatter")
        metadata = match.group(1)
        self.assertRegex(metadata, r"(?m)^name:\\s*MentorKit\\s*$")
        self.assertRegex(metadata, r"(?m)^description:\\s*.+$")

    def test_skill_frontmatter_name_matches_directory(self):
        content = self.read(".github/skills/mentorkit/SKILL.md")
        match = re.match(r"^---\\s*\\n(.*?)\\n---\\s*\\n", content, re.S)
        self.assertIsNotNone(match, "SKILL.md must start with YAML frontmatter")
        self.assertRegex(match.group(1), r"(?m)^name:\\s*mentorkit\\s*$")
        self.assertRegex(match.group(1), r"(?m)^description:\\s*.+$")

    def test_skill_registry_references_resolve_without_leading_whitespace(self):
        for relative in (
            ".github/agents/mentorkit.agent.md",
            ".github/skills/mentorkit/SKILL.md",
        ):
            content = self.read(relative)
            self.assertNotRegex(content, r"`\\s+\\.mentorkit/skills/REGISTRY\\.md`")
            self.assertIn("`.mentorkit/skills/REGISTRY.md`", content)

    def test_copilot_instructions_delegate_to_canonical_odd_contract(self):
        content = self.read(".github/copilot-instructions.md")
        self.assertIn("`.mentorkit/odd/CONTRACT.md`", content)
        self.assertIn("A finding is not authorization", content)
        self.assertIn("Verify using the repository's actual checks", content)

    def test_bash_installer_preserves_conflicting_copilot_files(self):
        content = self.read("bootstrap.sh")
        self.assertIn("copy_vscode_file()", content)
        self.assertIn("copy_vscode_tree()", content)
        self.assertIn('cmp -s "$source" "$destination"', content)
        self.assertIn('cmp -s "$source_file" "$target"', content)
        self.assertIn('copy_vscode_tree "$REPO_DIR/.github/skills"', content)
        self.assertIn('copy_vscode_tree "$REPO_DIR/.github/agents"', content)
        self.assertIn('copy_vscode_file "$REPO_DIR/.github/copilot-instructions.md"', content)

    def test_powershell_installer_preserves_conflicting_copilot_files(self):
        content = self.read("bootstrap.ps1")
        self.assertIn("function Copy-VSCodeFileIfUnchanged", content)
        self.assertIn("function Copy-VSCodeTreeIfUnchanged", content)
        self.assertIn("Get-FileHash -LiteralPath $Source -Algorithm SHA256", content)
        self.assertIn("Copy-VSCodeTreeIfUnchanged (Join-Path $root.FullName \".github/skills\")", content)
        self.assertIn("Copy-VSCodeTreeIfUnchanged (Join-Path $root.FullName \".github/agents\")", content)
        self.assertIn("Copy-VSCodeFileIfUnchanged $copilotInstructions", content)


if __name__ == "__main__":
    unittest.main()
