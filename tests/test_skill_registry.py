"""Contract tests for canonical skills and runtime mirrors."""
from pathlib import Path
import re
import unittest

ROOT = Path.cwd()
SKILLS = (
    "cognitive-doc-design",
    "work-unit-commits",
    "chained-pr",
    "skill-creator",
    "skill-improver",
    "skill-registry",
    "archify",
)
RUNTIMES = (
    ".agents/skills",
    ".claude/skills",
    ".opencode/skills",
    ".cursor/skills",
    ".github/skills",
)


class SkillRegistryTests(unittest.TestCase):
    def test_registry_contains_every_canonical_skill(self):
        registry = (ROOT / ".mentorkit/skills/REGISTRY.md").read_text(encoding="utf-8")
        for name in SKILLS:
            with self.subTest(skill=name):
                self.assertIn(f".mentorkit/skills/{name}/SKILL.md", registry)

    def test_canonical_skills_have_required_metadata_and_sections(self):
        for name in SKILLS:
            path = ROOT / ".mentorkit/skills" / name / "SKILL.md"
            with self.subTest(skill=name):
                content = path.read_text(encoding="utf-8")
                self.assertTrue(content.startswith("---\n"))
                self.assertRegex(content, rf"(?m)^name: {re.escape(name)}$")
                self.assertRegex(content, r"(?m)^description: .+")
                for section in ("Activation contract", "Hard rules", "Workflow", "Output contract"):
                    self.assertIn(f"## {section}", content)

    def test_every_skill_declares_its_odd_lifecycle_activation(self):
        for name in SKILLS:
            path = ROOT / ".mentorkit/skills" / name / "SKILL.md"
            content = path.read_text(encoding="utf-8")
            with self.subTest(skill=name):
                self.assertIn("## ODD lifecycle activation", content)
                self.assertIn("Primary phase:", content)

    def test_registry_defines_phase_aware_routing(self):
        registry = (ROOT / ".mentorkit/skills/REGISTRY.md").read_text(encoding="utf-8")
        for phase in ("EXPLORE / UNCERTAINTY", "PLAN / ROUTE", "IMPLEMENT", "VERIFY / REVIEW", "COMMIT"):
            with self.subTest(phase=phase):
                self.assertIn(phase, registry)
        for name in SKILLS:
            with self.subTest(skill=name):
                self.assertIn(f"`{name}`", registry)
        self.assertIn("not a mandatory checklist", registry)
        self.assertIn("SMALL", registry)

    def test_odd_contract_and_orchestrator_define_skill_timing(self):
        contract = (ROOT / ".mentorkit/odd/CONTRACT.md").read_text(encoding="utf-8")
        orchestrator = (ROOT / ".opencode/skills/odd-orchestrator/SKILL.md").read_text(encoding="utf-8")
        for content in (contract, orchestrator):
            with self.subTest(document="contract" if content == contract else "orchestrator"):
                self.assertIn("Phase-aware", content) if "Phase-aware" in content else self.assertIn("phase-aware", content.lower())
                for name in SKILLS:
                    self.assertIn(f"`{name}`", content)

    def test_archify_is_optional_pinned_and_read_only(self):
        content = (ROOT / ".mentorkit/skills/archify/SKILL.md").read_text(encoding="utf-8")
        for required in ("3.3.5", "Node.js", "read-only", "Graphify", "Security Gate", "ODD remains responsible"):
            with self.subTest(required=required):
                self.assertIn(required, content)
        self.assertNotRegex(content, r"(?im)^\s*(?:\$|>)?\s*(?:npx|npm\s+exec)\b[^\r\n]*@latest")
        self.assertNotIn("pr attach", content)
        self.assertIn("Do not persist artifacts inside the analyzed repository", content)
        self.assertIn("No ejecutar scripts, hooks, tests, builds", content)

    def test_runtime_mirrors_match_canonical_content(self):
        for name in SKILLS:
            canonical = (ROOT / ".mentorkit/skills" / name / "SKILL.md").read_bytes()
            for runtime in RUNTIMES:
                with self.subTest(skill=name, runtime=runtime):
                    mirror = ROOT / runtime / name / "SKILL.md"
                    self.assertTrue(mirror.is_file(), f"Missing runtime skill: {mirror}")
                    self.assertEqual(canonical, mirror.read_bytes())


if __name__ == "__main__":
    unittest.main()
