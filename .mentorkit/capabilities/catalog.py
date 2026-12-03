"""Explicit, bounded JSON-file capability catalog source.

The catalog is opt-in and never scans skills, agent configuration, or arbitrary
repository files. Each top-level JSON file contains exactly one descriptor.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping


class DirectoryCapabilitySource:
    """Read descriptors from one explicitly configured directory."""

    MAX_FILES = 100
    MAX_FILE_BYTES = 64 * 1024

    def __init__(self, directory: str | Path, *, source_id: str = "local-json-catalog"):
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("source_id must be a non-empty string")
        self._directory = Path(directory).expanduser()
        self._source_id = source_id.strip()

    @property
    def source_id(self) -> str:
        return self._source_id

    def list_descriptors(self) -> tuple[Mapping[str, Any], ...]:
        root = self._directory.resolve(strict=True)
        if not root.is_dir():
            raise ValueError("configured capability catalog is not a directory")
        files = sorted(root.glob("*.json"), key=lambda item: item.name.casefold())
        if len(files) > self.MAX_FILES:
            raise ValueError("capability catalog exceeds the file limit")
        descriptors: list[Mapping[str, Any]] = []
        for path in files:
            if path.is_symlink() or not path.is_file():
                raise ValueError("catalog entries must be regular, non-symlink JSON files")
            resolved = path.resolve(strict=True)
            if resolved.parent != root:
                raise ValueError("catalog entry escapes its configured directory")
            size = resolved.stat().st_size
            if size <= 0 or size > self.MAX_FILE_BYTES:
                raise ValueError("catalog descriptor file has an invalid size")
            with resolved.open("r", encoding="utf-8") as stream:
                value = json.load(stream)
            if not isinstance(value, dict):
                raise ValueError("each catalog file must contain one JSON object")
            descriptors.append(value)
        return tuple(descriptors)
