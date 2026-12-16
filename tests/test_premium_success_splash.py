import unittest
from pathlib import Path


class PremiumSuccessSplashTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / "bootstrap.sh").read_text(
            encoding="utf-8"
        )

    def test_uses_premium_navy_and_gold_palette(self):
        self.assertIn("_SP_FRAME=\"$(_sp_fg '71;85;105' 241 90)\"", self.source)
        self.assertIn("accent=\"$(_sp_fg '232;190;92' 220 33)\"", self.source)
        self.assertIn("ok=\"$(_sp_fg '134;239;172' 120 32)\"", self.source)

    def test_communicates_odd_and_uses_actionable_copy(self):
        self.assertIn("ODD  ·  INGENIERÍA DE SOFTWARE AGÉNTICA", self.source)
        self.assertIn("ODD  |  INGENIERIA DE SOFTWARE AGENTICA", self.source)
        self.assertIn("'TU FLUJO ODD'", self.source)
        self.assertIn("'Autoriza y explora el cambio antes de actuar.'", self.source)
        self.assertIn("'Planifica e implementa con el proceso adecuado.'", self.source)
        self.assertIn("'Verifica la evidencia y cierra la entrega.'", self.source)

    def test_preserves_terminal_fallback_contract(self):
        for token in (
            '[[ -n "${NO_COLOR:-}" || ! -t 1 || "${TERM:-dumb}" == "dumb" ]]',
            "if (( _SP_UTF8 )) && (( ${#probe} != 1 )); then _SP_UTF8=0; fi",
            "if (( cols >= 66 )); then",
            "else\n        framed=0;",
            "_SP_COLOR=3",
            "_SP_COLOR=2",
            "_SP_COLOR=1",
            "_SP_COLOR=0",
        ):
            self.assertIn(token, self.source)

    def test_splash_remains_dependency_free(self):
        self.assertNotIn("rich", self.source.lower())
        self.assertNotIn("npm install", self.source.lower())


if __name__ == "__main__":
    unittest.main()
