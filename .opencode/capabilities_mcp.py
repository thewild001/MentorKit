#!/usr/bin/env python3
"""OpenCode MCP entrypoint for MentorKit's read-only capability bridge."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# The shared runtime package is installed under the project-level hidden core.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
MENTORKIT_CORE = PROJECT_ROOT / ".mentorkit"
if str(MENTORKIT_CORE) not in sys.path:
    sys.path.insert(0, str(MENTORKIT_CORE))


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from capabilities.catalog import DirectoryCapabilitySource
from capabilities.mcp import CapabilityMCPServer
from capabilities.resolution import TrustedEntrypointRegistry
from capabilities.runtime import OpenCodeCapabilityBridge


def main() -> int:
    catalog_dir = os.environ.get("MENTORKIT_CAPABILITY_CATALOG")
    sources = [DirectoryCapabilitySource(catalog_dir)] if catalog_dir else []
    raw_allowlist = os.environ.get("MENTORKIT_CAPABILITY_ENTRYPOINTS", "{}")
    try:
        allowlist = json.loads(raw_allowlist)
        if not isinstance(allowlist, dict):
            raise ValueError("entrypoint allowlist must be a JSON object")
        registry = TrustedEntrypointRegistry(allowlist)
    except (json.JSONDecodeError, TypeError, ValueError):
        print("MentorKit capability MCP: invalid entrypoint allowlist configuration", file=sys.stderr)
        return 2
    bridge = OpenCodeCapabilityBridge(sources, entrypoints=registry)
    CapabilityMCPServer(bridge).serve()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
