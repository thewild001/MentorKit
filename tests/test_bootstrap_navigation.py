import unittest
from pathlib import Path


class BootstrapNavigationTests(unittest.TestCase):
    def test_menu_cursor_updates_are_safe_with_errexit(self):
        bootstrap = Path(__file__).resolve().parents[1] / 'bootstrap.sh'
        source = bootstrap.read_text(encoding='utf-8')

        # Post-increment returns the old value; at zero this exits with status 1.
        self.assertNotIn('((cursor++))', source)
        self.assertNotIn('((cursor--))', source)
        self.assertGreaterEqual(source.count('cursor=$((cursor + 1))'), 2)
        self.assertGreaterEqual(source.count('cursor=$((cursor - 1))'), 2)


if __name__ == '__main__':
    unittest.main()
