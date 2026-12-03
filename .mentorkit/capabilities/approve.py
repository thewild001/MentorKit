"""Manual entrypoint for trusted host-side capability approval.

Run this command yourself from a separately opened terminal. Never delegate
typing the approval challenge to an agent or pass confirmation through flags.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

from .broker import CapabilityApprovalBroker, load_approval_command
from .resolution import TrustedEntrypointRegistry


def _load_registry(path: Path, project_root: Path) -> TrustedEntrypointRegistry:
    path = path.expanduser()
    if path.is_symlink() or not path.is_file():
        raise ValueError("entrypoint registry must be a regular, non-symlink host config file")
    resolved = path.resolve(strict=True)
    if resolved.is_relative_to(project_root):
        raise ValueError("trusted entrypoint registry must be outside the project workspace")
    if os.name != "nt":
        stat = resolved.stat()
        if stat.st_uid != os.getuid() or stat.st_mode & 0o077:
            raise ValueError("entrypoint registry must be owned by the current user with mode 0600 or stricter")
    if resolved.stat().st_size <= 0 or resolved.stat().st_size > 16 * 1024:
        raise ValueError("entrypoint registry has an invalid size")
    with resolved.open("r", encoding="utf-8") as stream:
        raw = json.load(stream)
    if not isinstance(raw, dict):
        raise ValueError("entrypoint registry must be a JSON object")
    return TrustedEntrypointRegistry(raw)


def _default_state_dir(project_root: Path) -> Path:
    project_id = hashlib.sha256(str(project_root).encode("utf-8")).hexdigest()[:24]
    if os.name == "nt":
        base = Path.home() / "AppData" / "Local" / "MentorKit" / "state"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "MentorKit" / "state"
    else:
        base = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "mentorkit"
    return base / project_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="PYTHONPATH=.mentorkit python -m capabilities.approve",
        description="Re-resolve and approve one ODD-scoped capability from this terminal.",
    )
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--catalog", type=Path, default=None)
    parser.add_argument("--entrypoints", type=Path, required=True)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--state-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    if not sys.stdin.isatty() or not sys.stdout.isatty():
        parser.error("interactive stdin/stdout are required; redirected streams are rejected")
    root = args.project_root.expanduser().resolve(strict=True)
    catalog = args.catalog or root / ".mentorkit" / "catalog" / "capabilities"
    if not catalog.is_absolute():
        catalog = root / catalog
    state_dir = (args.state_dir or _default_state_dir(root)).expanduser()
    if state_dir.is_symlink() or state_dir.resolve(strict=False).is_relative_to(root):
        parser.error("state directory must be a non-symlink path outside the project workspace")
    state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    state_dir = state_dir.resolve(strict=True)
    if state_dir.is_relative_to(root):
        parser.error("state directory must be outside the project workspace")
    if os.name != "nt":
        if state_dir.stat().st_uid != os.getuid():
            parser.error("state directory must be owned by the current user")
        os.chmod(state_dir, 0o700)
    database = state_dir / "authorization.sqlite3"

    print("MentorKit approval broker — independently launched host terminal")
    print("Review the ODD task, capability purpose, permissions, effects, and plan digest.")
    print("Do not let an agent or another process type the confirmation challenge.")
    request_path = args.request.expanduser()
    if request_path.is_symlink() or not request_path.is_file():
        parser.error("request must be a regular, non-symlink file")
    request_path = request_path.resolve(strict=True)
    if request_path.is_relative_to(root):
        parser.error("request file must be outside the project workspace")
    if os.name != "nt":
        request_stat = request_path.stat()
        if request_stat.st_uid != os.getuid() or request_stat.st_mode & 0o077:
            parser.error("request file must be owned by the current user with mode 0600 or stricter")
    try:
        command = load_approval_command(request_path)
        registry = _load_registry(args.entrypoints, root)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    broker = CapabilityApprovalBroker(
        project_root=root,
        catalog_dir=catalog,
        entrypoints=registry,
        database=database,
    )
    try:
        result = broker.approve(command)
    except Exception as exc:
        print(f"Approval failed closed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3
    finally:
        broker.close()
    print(f"Decision: {'APPROVED' if result.approved else 'DENIED'}")
    print(f"Plan SHA-256: {result.plan_digest}")
    print(f"ODD event: {result.event.event_id}")
    print(f"Event sequence: {result.event.sequence}")
    print(f"Event hash: {result.event.event_hash}")
    print("Execution: DISABLED (approval only; no capability was executed)")
    return 0 if result.approved else 2


if __name__ == "__main__":
    raise SystemExit(main())
