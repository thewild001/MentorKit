import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class GraphicalSplashTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / ".opencode/mentorkit_splash.py").read_text(encoding="utf-8")
        cls.bootstrap = (ROOT / "bootstrap.sh").read_text(encoding="utf-8")
        cls.powershell = (ROOT / "bootstrap.ps1").read_text(encoding="utf-8")
        cls.runtime = (ROOT / ".opencode/mentorkit.py").read_text(encoding="utf-8")

    def test_module_is_valid_python_and_uses_only_standard_library(self):
        ast.parse(self.source)
        for dependency in ("PIL", "PySide", "PyQt", "customtkinter", "requests"):
            self.assertNotIn(dependency, self.source)

    def test_gui_matches_the_tech_innovator_reference(self):
        for token in ("#070D1B", "#18A8F8", "#815BFF", "Mentor", "Kit",
                      "Autorizar", "Explorar", "Planificar", "Implementar",
                      "Verificar", "Entregar", "_draw_network", "mainloop"):
            with self.subTest(token=token):
                self.assertIn(token, self.source)

    def test_gui_is_invoked_only_after_successful_install(self):
        self.assertLess(self.bootstrap.index('echo -e "  \\033[0;32mAdaptadores instalados:'),
                        self.bootstrap.index("show_graphical_success_splash()"))
        self.assertLess(self.powershell.index('Write-Host ("Adaptadores instalados:'),
                        self.powershell.index('$splashScript = Join-Path $root.FullName ".opencode/mentorkit_splash.py"'))

    def test_headless_or_missing_tk_keeps_terminal_summary(self):
        self.assertIn("except Exception:", self.source)
        self.assertIn("return 2", self.source)
        self.assertIn("if ! show_graphical_success_splash; then", self.bootstrap)
        self.assertIn("show_success_splash\\nif ! show_graphical_success_splash", self.bootstrap)
        self.assertIn("import tkinter", self.bootstrap)
        self.assertIn("for candidate in python3 python", self.bootstrap)
        self.assertIn('foreach ($candidateName in @("python", "py"))', self.powershell)
        self.assertIn('import tkinter', self.powershell)
        self.assertIn("Show-PremiumSuccessSplash\\n  if ($env:MENTORKIT_SPLASH_MODE", self.powershell)

    def test_global_runtime_installs_the_splash_module(self):
        self.assertIn('".opencode/mentorkit_splash.py"', self.runtime)
        self.assertIn("mentorkit_splash.py", self.bootstrap)
        self.assertIn('"mentorkit_splash.py"', self.powershell)

    def test_graphical_welcome_is_independent_of_selected_adapter(self):
        self.assertNotIn("has_context opencode || return 1", self.bootstrap)
        self.assertIn('splash_script="$REPO_DIR/.opencode/mentorkit_splash.py"', self.bootstrap)
        self.assertIn('$splashScript = Join-Path $root.FullName ".opencode/mentorkit_splash.py"', self.powershell)
        launcher = self.powershell[self.powershell.index('$splashScript = Join-Path $root.FullName ".opencode/mentorkit_splash.py"'):]
        self.assertNotIn('($selected -contains "opencode")', launcher)

    def test_small_displays_fall_back_instead_of_clipping_the_window(self):
        self.assertIn("if screen_w < WIDTH + 40 or screen_h < HEIGHT + 80:", self.source)
        self.assertIn('root.destroy()\\n            return 2', self.source)

    def test_window_uses_fade_in_and_five_second_fade_out(self):
        self.assertIn("FADE_IN_MS = 700", self.source)
        self.assertIn("FADE_OUT_MS = 5000", self.source)
        self.assertIn('root.attributes("-alpha", 0.0)', self.source)
        self.assertIn('root.attributes("-alpha", opacity)', self.source)
        self.assertIn("fade_out_elapsed / FADE_OUT_MS", self.source)
        self.assertIn("FADE_IN_MS + duration_ms + FADE_OUT_MS", self.source)

    def test_uses_portable_tk_default_fonts(self):
        self.assertIn('"TkDefaultFont"', self.source)
        self.assertNotIn('"Segoe UI"', self.source)


if __name__ == "__main__":
    unittest.main()
