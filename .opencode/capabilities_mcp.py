#!/usr/bin/env python3
"""OpenCode MCP entrypoint for MentorKit's read-only capability bridge."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
RUNTIME_CAPABILITIES = ROOT / ".mentorkit" / "capabilities" / "runtime"
if str(RUNTIME_CAPABILITIES) not in sys.path:
    sys.path.insert(0, str(RUNTIME_CAPABILITIES))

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
