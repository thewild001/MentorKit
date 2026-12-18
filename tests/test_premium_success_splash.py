import unittest
from pathlib import Path


class PremiumSuccessSplashTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.source = (root / "bootstrap.sh").read_text(encoding="utf-8")
        cls.powershell_source = (root / "bootstrap.ps1").read_text(encoding="utf-8")

    def test_uses_tech_navy_blue_and_violet_palette(self):
        self.assertIn('_SP_FRAME="$(_sp_fg \'30;64;96\' 238 24)"', self.source)
        self.assertIn('accent="$(_sp_fg \'56;189;248\' 39 36)"', self.source)
        self.assertIn('purple="$(_sp_fg \'139;92;246\' 135 35)"', self.source)
        self.assertIn('ok="$(_sp_fg \'134;239;172\' 120 32)"', self.source)

    def test_communicates_odd_and_uses_actionable_copy(self):
        self.assertIn("ODD  ·  INGENIERÍA DE SOFTWARE AGÉNTICA", self.source)
        self.assertIn("ODD  |  INGENIERIA DE SOFTWARE AGENTICA", self.source)
        self.assertIn("TU FLUJO ODD", self.source)
        self.assertIn("'Autoriza y explora el cambio antes de actuar.'", self.source)
        self.assertIn("'Planifica e implementa con el proceso adecuado.'", self.source)
        self.assertIn("'Verifica la evidencia y cierra la entrega.'", self.source)

    def test_preserves_terminal_rendering_capabilities(self):
        for token in (
            '[[ -n "${NO_COLOR:-}" || ! -t 1 || "${TERM:-dumb}" == "dumb" ]]',
            "if (( _SP_UTF8 )) && (( ${#probe} != 1 )); then _SP_UTF8=0; fi",
            "if (( cols >= 66 )); then",
            "framed=0;",
            "_SP_COLOR=3",
            "_SP_COLOR=2",
            "_SP_COLOR=1",
            "_SP_COLOR=0",
        ):
            self.assertIn(token, self.source)

    def test_powershell_uses_the_same_premium_success_experience(self):
        for token in (
            "56;189;248",
            "139;92;246",
            "134;239;172",
            "TU FLUJO ODD",
            "Autoriza y explora el cambio antes de actuar.",
            "Planifica e implementa con el proceso adecuado.",
            "Verifica la evidencia y cierra la entrega.",
            "Show-PremiumSuccessSplash",
            "NO_COLOR",
        ):
            with self.subTest(token=token):
                self.assertIn(token, self.powershell_source)

        self.assertLess(
            self.powershell_source.index("if ($LASTEXITCODE -ne 0)"),
            self.powershell_source.index("Show-PremiumSuccessSplash"),
        )
        self.assertNotIn("PRIMEROS PASOS", self.powershell_source)
        self.powershell_source.encode("ascii")

    def test_tech_innovator_neural_network_motif_is_present(self):
        for token in ("◇────●────◇", "o----+----o", "networkTop", "networkBottom"):
            with self.subTest(token=token):
                self.assertIn(token, self.source + self.powershell_source)

    def test_bash_network_rows_are_centered_with_exact_visible_widths(self):
        self.assertIn('network_left=$(( (_SP_W - ${#network_top}) / 2 ))', self.source)
        self.assertIn('_sp_row "$network_left" "${#network_top}"', self.source)
        self.assertIn('_sp_row "$network_left" "${#network_mid}"', self.source)
        self.assertIn('_sp_row "$network_left" "${#network_bottom}"', self.source)
        self.assertNotIn('_sp_row 0 35', self.source)

    def test_graphical_splash_is_optional_and_console_summary_is_preserved(self):
        self.assertIn("if ! show_graphical_success_splash; then", self.source)
        self.assertIn('[[ "${MENTORKIT_SPLASH_MODE:-graphical}" != "terminal" ]] || return 1', self.source)
        self.assertIn("show_success_splash\nif ! show_graphical_success_splash", self.source)
        self.assertIn("Show-PremiumSuccessSplash\n  if ($env:MENTORKIT_SPLASH_MODE", self.powershell_source)
        self.assertIn('".opencode/mentorkit_splash.py"', (Path(__file__).resolve().parents[1] / ".opencode/mentorkit.py").read_text(encoding="utf-8"))

    def test_console_summary_is_rendered_before_graphical_window(self):
        self.assertLess(
            self.source.index("show_success_splash\nif ! show_graphical_success_splash"),
            self.source.index("if ! show_graphical_success_splash; then"),
        )
        self.assertLess(
            self.powershell_source.index("Show-PremiumSuccessSplash\n  if ($env:MENTORKIT_SPLASH_MODE"),
            self.powershell_source.index("$splashScript = Join-Path"),
        )

    def test_splash_remains_dependency_free(self):
        self.assertNotIn("rich", self.source.lower())
        self.assertNotIn("npm install", self.source.lower())


if __name__ == "__main__":
    unittest.main()
