"""Interactive CLI approval surface for a foreground host-side broker.

The CLI returns a user-interface outcome only. It does not mint a trusted ODD
approval event, sign an authorization decision, or enable capability execution.
"""
from __future__ import annotations

import sys
import time
import unicodedata
from typing import TextIO

from .approval import ApprovalOutcome, ApprovalRequest, ApprovalSurface


def _terminal_text(value: str, *, limit: int = 240) -> str:
    """Strip terminal control/format characters from untrusted display text."""
    safe = "".join(
        " " if char in "\r\n\t" else char
        for char in value
        if unicodedata.category(char) not in {"Cc", "Cf", "Cs"}
    )
    return " ".join(safe.split())[:limit]


def _is_tty(stream: TextIO) -> bool:
    try:
        return callable(getattr(stream, "isatty", None)) and stream.isatty() is True
    except (OSError, ValueError):
        return False


class CLIApprovalSurface(ApprovalSurface):
    """Human-visible approval prompt; requires interactive stdin and stdout.

    Launch the owning broker explicitly from a terminal session the user opened
    independently of the agent. TTY detection only rejects redirected streams;
    it cannot prove that a terminal is independent or that a human is present.
    """

    def __init__(self, *, stdin: TextIO | None = None, stdout: TextIO | None = None):
        self._stdin = sys.stdin if stdin is None else stdin
        self._stdout = sys.stdout if stdout is None else stdout

    def request_approval(self, request: ApprovalRequest) -> ApprovalOutcome:
        if not isinstance(request, ApprovalRequest):
            raise TypeError("request must be an ApprovalRequest")
        if not _is_tty(self._stdin) or not _is_tty(self._stdout):
            return self._outcome(request, False, "interactive terminal required; redirected streams are rejected")
        if request.expires_at <= int(time.time()):
            return self._outcome(request, False, "approval request has expired")

        self._write_request(request)
        challenge = f"APPROVE {request.plan_digest[:12]}"
        self._stdout.write("\nTo approve this exact plan, type the following phrase: ")
        self._stdout.write(challenge)
        self._stdout.write("\nAnything else denies the request. No default approval is available.\n> ")
        self._stdout.flush()

        try:
            response = self._stdin.readline(160)
        except (OSError, ValueError):
            return self._outcome(request, False, "approval input could not be read")
        if not isinstance(response, str) or not response.endswith("\n"):
            return self._outcome(request, False, "approval input was incomplete")
        if response.rstrip("\r\n") != challenge:
            return self._outcome(request, False, "human approval was not confirmed")
        if request.expires_at <= int(time.time()):
            return self._outcome(request, False, "approval request expired while awaiting confirmation")
        return self._outcome(request, True, "interactive confirmation received; broker validation still required")

    @staticmethod
    def _outcome(request: ApprovalRequest, approved: bool, reason: str) -> ApprovalOutcome:
        return ApprovalOutcome(request.request_id, request.plan_digest, approved, reason)

    def _write_request(self, request: ApprovalRequest) -> None:
        out = self._stdout
        out.write("\n=== MENTORKIT CAPABILITY APPROVAL ===\n")
        out.write(f"ODD scope: {_terminal_text(request.odd_reference, limit=256)}\n")
        if request.odd_summary:
            out.write(f"ODD task: {_terminal_text(request.odd_summary, limit=512)}\n")
        out.write(f"Principal: {_terminal_text(request.principal, limit=256)}\n")
        out.write(f"Policy version: {_terminal_text(request.policy_version, limit=128)}\n")
        out.write(f"Request: {_terminal_text(request.request_id, limit=128)}\n")
        out.write(f"Expires (Unix): {request.expires_at}\n")
        out.write(f"Plan SHA-256: {request.plan_digest}\n")
        out.write("Input values: REDACTED (only metadata is shown)\n\n")
        for index, item in enumerate(request.scope, start=1):
            out.write(f"{index}. {_terminal_text(item.name, limit=160)}")
            out.write(f" [{_terminal_text(item.capability_id, limit=192)} @ {_terminal_text(item.version, limit=64)}]\n")
            out.write(f"   Purpose: {_terminal_text(item.description, limit=512)}\n")
            out.write(f"   Source: {_terminal_text(item.source, limit=128)}\n")
            out.write(f"   Descriptor SHA-256: {item.descriptor_fingerprint}\n")
            out.write(f"   Adapter / entrypoint: {_terminal_text(item.adapter, limit=128)} / ")
            out.write(f"{_terminal_text(item.entrypoint_key, limit=128)}\n")
            out.write(f"   Permissions: {self._list(item.permissions)}\n")
            out.write(f"   Effects: {self._list(item.effects)}\n")
            out.write(f"   Outputs: {self._list(tuple(f'{name}:{kind}' for name, kind in item.outputs))}\n")
            if item.inputs:
                out.write("   Inputs (values redacted):\n")
                for field in item.inputs:
                    out.write(
                        f"     - {_terminal_text(field.name, limit=128)} "
                        f"[{_terminal_text(field.value_type, limit=32)}; "
                        f"length={field.length}; fingerprint={field.fingerprint[:12]}]\n"
                    )
        out.write("\nReview the declared purpose and effects before approving.\n")
        out.flush()

    @staticmethod
    def _list(values: tuple[str, ...]) -> str:
        return ", ".join(_terminal_text(value, limit=160) for value in values) or "(none)"
