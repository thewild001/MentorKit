"""Premium terminal approval surface for the foreground host-side broker.

Rich is an optional presentation enhancement. The standard-library renderer
remains available as a portable fallback. This module only returns an
untrusted UI outcome; it never signs or authorizes a capability.
"""
from __future__ import annotations

import sys
import time
from datetime import datetime
import unicodedata
from typing import TextIO

from .approval import ApprovalOutcome, ApprovalRequest, ApprovalSurface


def _terminal_text(value: str, *, limit: int = 240) -> str:
    """Strip terminal control/format characters from untrusted display text."""
    safe = "".join(
        " " if char in "\r\n\t" or unicodedata.category(char) in {"Cc", "Cf", "Cs"}
        else char
        for char in value
    )
    return " ".join(safe.split())[:limit]


def _expiry_label(timestamp: int) -> str:
    """Render a local, timezone-aware expiry while retaining a safe fallback."""
    try:
        return datetime.fromtimestamp(timestamp).astimezone().isoformat(timespec="seconds")
    except (OverflowError, OSError, ValueError):
        return f"Unix timestamp {timestamp}"


def _is_tty(stream: TextIO) -> bool:
    try:
        return callable(getattr(stream, "isatty", None)) and stream.isatty() is True
    except (OSError, ValueError):
        return False


class CLIApprovalSurface(ApprovalSurface):
    """Human-visible approval prompt; requires interactive stdin and stdout.

    Rich is used when installed and the output stream is interactive. Otherwise
    the same information is rendered using plain standard-library output.
    TTY detection rejects redirected streams but cannot prove a human is present.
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
        self._write_challenge(challenge)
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
        if _is_tty(self._stdout) and self._write_rich_request(request):
            return
        self._write_plain_request(request)

    def _write_rich_request(self, request: ApprovalRequest) -> bool:
        """Render a polished panel without treating descriptor text as markup."""
        try:
            from rich.console import Console, Group
            from rich.panel import Panel
            from rich.table import Table
            from rich.text import Text
        except ImportError:
            return False

        console = Console(
            file=self._stdout,
            force_terminal=_is_tty(self._stdout),
            color_system="auto" if _is_tty(self._stdout) else None,
            width=100,
            highlight=False,
            markup=False,
            soft_wrap=True,
        )
        brand = Text("MENTORKIT", style="bold cyan")
        brand.append("  /  SECURITY GATE", style="bold")
        brand.append("                                      TRUST & AUTHORIZATION", style="dim")
        intro = Text("Review this operation before granting authorization.", style="dim")
        metadata = Table.grid(padding=(0, 1))
        metadata.add_column(style="dim", no_wrap=True)
        metadata.add_column(overflow="fold")
        metadata.add_row("ODD scope:", Text(_terminal_text(request.odd_reference, limit=256)))
        if request.odd_summary:
            metadata.add_row("ODD task:", Text(_terminal_text(request.odd_summary, limit=512)))
        metadata.add_row("Principal:", Text(_terminal_text(request.principal, limit=256)))
        metadata.add_row("Policy:", Text(_terminal_text(request.policy_version, limit=128)))
        metadata.add_row("Request:", Text(_terminal_text(request.request_id, limit=128)))
        metadata.add_row("Expires:", _expiry_label(request.expires_at))
        metadata.add_row("Plan SHA-256:", request.plan_digest)
        metadata.add_row("Input values:", "REDACTED (metadata only)")

        scope_panels = []
        for index, item in enumerate(request.scope, start=1):
            details = Table.grid(padding=(0, 1))
            details.add_column(style="dim", no_wrap=True)
            details.add_column(overflow="fold")
            details.add_row("Capability:", Text(_terminal_text(item.capability_id, limit=192)))
            details.add_row("Purpose:", Text(_terminal_text(item.description, limit=512)))
            details.add_row("Version / source:", Text(
                f"{_terminal_text(item.version, limit=64)} / {_terminal_text(item.source, limit=128)}"
            ))
            details.add_row("Descriptor SHA-256:", item.descriptor_fingerprint)
            details.add_row("Adapter / entrypoint:", Text(
                f"{_terminal_text(item.adapter, limit=128)} / {_terminal_text(item.entrypoint_key, limit=128)}"
            ))
            details.add_row("Permissions:", Text(self._list(item.permissions)))
            details.add_row("Effects:", Text(self._list(item.effects)))
            details.add_row("Outputs:", Text(self._list(tuple(
                f"{name}:{kind}" for name, kind in item.outputs
            ))))
            if item.inputs:
                disclosures = []
                for field in item.inputs:
                    disclosures.append(
                        f"{_terminal_text(field.name, limit=128)} "
                        f"[{_terminal_text(field.value_type, limit=32)}; "
                        f"length={field.length}; fingerprint={field.fingerprint[:12]}]"
                    )
                details.add_row("Inputs:", Text("\n".join(disclosures)))
            scope_panels.append(Panel(
                details,
                title=Text(f"SCOPE {index:02d} · {_terminal_text(item.name, limit=160)}", style="bold"),
                border_style="bright_blue",
                padding=(0, 1),
            ))

        challenge_note = Text("Approval challenge", style="dim")
        challenge_note.append("\nType the exact phrase below. Any other input denies the request.")
        content = Group(
            brand,
            intro,
            Panel(metadata, title="[bold]ACTION REVIEW[/]", border_style="cyan", padding=(1, 2)),
            *scope_panels,
            Panel(
                Group(challenge_note, Text(f"APPROVE {request.plan_digest[:12]}", style="bold bright_white on dark_green")),
                title="[bold]EXPLICIT APPROVAL REQUIRED[/]",
                border_style="green",
                padding=(1, 2),
            ),
            Text("Single-use authorization · Plan-bound · No execution from this screen", style="dim"),
        )
        console.print(Panel(content, border_style="bright_blue", padding=(1, 2)))
        return True

    def _write_challenge(self, challenge: str) -> None:
        try:
            from rich.console import Console
            from rich.text import Text
        except ImportError:
            self._stdout.write(
                "\nTo approve this exact plan, type the following phrase: "
                f"{challenge}\nAnything else denies the request. No default approval is available.\n> "
            )
            self._stdout.flush()
            return
        console = Console(
            file=self._stdout,
            force_terminal=_is_tty(self._stdout),
            color_system="auto" if _is_tty(self._stdout) else None,
            width=100,
            highlight=False,
            markup=False,
        )
        prompt = Text("\n> ")
        prompt.append(challenge, style="bold green")
        prompt.append("  ·  anything else denies", style="dim")
        console.print(prompt, end="")
        self._stdout.write(" ")
        self._stdout.flush()

    def _write_plain_request(self, request: ApprovalRequest) -> None:
        out = self._stdout
        out.write("\n=== MENTORKIT · SECURITY GATE ===\n")
        out.write("Review this operation before granting authorization.\n\n")
        out.write(f"ODD scope: {_terminal_text(request.odd_reference, limit=256)}\n")
        if request.odd_summary:
            out.write(f"ODD task: {_terminal_text(request.odd_summary, limit=512)}\n")
        out.write(f"Principal: {_terminal_text(request.principal, limit=256)}\n")
        out.write(f"Policy version: {_terminal_text(request.policy_version, limit=128)}\n")
        out.write(f"Request: {_terminal_text(request.request_id, limit=128)}\n")
        out.write(f"Expires: {_expiry_label(request.expires_at)}\n")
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
