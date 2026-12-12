"""Windows regression coverage for the codebase-memory-mcp installer."""
import hashlib
import importlib.util
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "mentorkit_installer_windows_test", ROOT / ".opencode" / "mentorkit.py"
)
mentorkit = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = mentorkit
SPEC.loader.exec_module(mentorkit)


class WindowsMcpInstallTests(unittest.TestCase):
    def test_binary_is_version_checked_after_leaving_temporary_extraction(self):
        payload = b"mock windows executable"
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("release/codebase-memory-mcp.exe", payload)
        archive_bytes = archive.getvalue()
        digest = hashlib.sha256(archive_bytes).hexdigest()
        pinned = mentorkit.CBM_VERSION.lstrip("v")

        with tempfile.TemporaryDirectory() as tmp:
            install_dir = Path(tmp) / "programs" / "codebase-memory-mcp"
            checked_paths = []

            def check_version(binary):
                binary = Path(binary)
                checked_paths.append(binary)
                self.assertEqual(binary.parent, install_dir)
                self.assertTrue(binary.name.endswith(".new"))
                self.assertTrue(binary.is_file())
                return pinned

            with (
                patch.object(mentorkit, "mcp_platform", return_value=("windows", "amd64")),
                patch.object(mentorkit, "mcp_install_dir", return_value=install_dir),
                patch.object(mentorkit, "find_mcp_binary", return_value=None),
                patch.object(mentorkit.platform, "system", return_value="Windows"),
                patch.object(
                    mentorkit,
                    "CBM_ASSETS",
                    {("windows", "amd64"): ("release.zip", digest)},
                ),
                patch("urllib.request.urlopen", return_value=io.BytesIO(archive_bytes)),
                patch.object(mentorkit, "mcp_version", side_effect=check_version),
            ):
                installed = mentorkit.install_mcp_binary()

            self.assertEqual(installed, install_dir / "codebase-memory-mcp.exe")
            self.assertEqual(len(checked_paths), 1)
            self.assertFalse(checked_paths[0].exists())
            self.assertEqual(installed.read_bytes(), payload)
            self.assertEqual(
                list(install_dir.glob("*.new")) + list(install_dir.glob(".*.new")),
                [],
            )


if __name__ == "__main__":
    unittest.main()
