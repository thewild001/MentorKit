# Installer cross-platform hardening and scope verification

## Objective

Stabilize MentorKit installation on Windows, macOS and Linux, and prove both global and project-scoped OpenCode installation paths through isolated CI runs.

## Findings

- Windows could fail while cleaning the temporary MCP extraction directory after executing the downloaded binary for its version check.
- Windows PowerShell launchers searched only a subset of the locations supported by the official `uv` installer.
- The root `install.sh` still contained an obsolete GitLab/OpenCode-only installer instead of delegating to the current GitHub bootstrap.
- The platform workflow exercised project scope but did not independently validate the global runtime layout.
- macOS Bash 3.2 with `set -u` treats expansion of an empty array as an unbound variable; the explicit context-selection path exposed this in the global install job.

## Acceptance criteria

- [x] A downloaded MCP executable is copied to a unique staging file outside `TemporaryDirectory` before the version probe; the temporary extraction directory no longer contains the executable.
- [x] A regression test verifies the Windows staging path and final installed artifact.
- [x] PowerShell install and verify launchers resolve `uv` from PATH, `~/.local/bin`, `~/.cargo/bin`, and LocalAppData's user installation location.
- [x] Root `install.sh` delegates to `bootstrap.sh` in a checkout and downloads the matching bootstrap when used as a one-liner.
- [x] Context selection handles empty arrays safely under macOS Bash 3.2 and `set -u`.
- [x] CI includes a global OpenCode installation and runtime verification on Linux, macOS and Windows.
- [ ] All project-scope and global-scope jobs pass on all three operating systems.
- [ ] The complete Python unit-test suite passes on all three operating systems.

## Implementation

- `.opencode/mentorkit.py`: stage MCP binary beside its final destination before running `--version`; keep cleanup out of the extraction temp directory.
- `.opencode/install-mentorkit.ps1` and `.opencode/mentorkit-verify.ps1`: consistent `uv` discovery.
- `bootstrap.sh`: safe empty-array expansion for Bash 3.2.
- `install.sh`: compatibility wrapper around the supported bootstrap.
- `.github/workflows/platform-smoke.yml`: global-scope CI matrix alongside existing project and per-context coverage.
- `tests/test_mcp_install_windows.py`: Windows MCP staging regression.

## Verification log

- Initial PR CI exposed a macOS Bash 3.2 failure in explicit context selection: `SELECTED_CONTEXTS[*]` expanded while the array was empty under `set -u`.
- Fixed both context deduplication and context membership checks with unset-safe array expansion.
- Re-running CI against the updated branch; final platform results are pending.

## Delivery

- Branch: `fix/installer-cross-platform-global-project`
- Pull request: #20
- Merge: not authorized
