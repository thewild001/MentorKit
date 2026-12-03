# Manual end-to-end validation — MENTORKIT · SECURITY GATE

This procedure validates the real foreground terminal approval surface and the in-process broker → executor handoff. It is intentionally limited to the built-in `RecordingExecutionAdapter`: **it records entrypoint and input field names only and performs no external effects**.

It does not validate production adapters, OS-native step-up authentication, or protection against a hostile process running as the same OS user.

## 1. Prepare a disposable capability

From the repository root, create `.mentorkit/odd/tasks/security-gate-manual.md`:

```markdown
# Security Gate manual verification

Status: in progress

## Objective
Verify the foreground approval prompt and recording-only broker execution without external effects.
```

Create `.mentorkit/catalog/.mentorkit/capabilities/security-gate-manual.json`:

```json
{
  "id": "manual:security-gate",
  "name": "Security Gate manual verification",
  "version": "1.0.0",
  "description": "Record a harmless verification invocation without external effects.",
  "kind": "tool",
  "entrypoint": {
    "adapter": "recording",
    "key": "inspect"
  },
  "permissions": ["repository.read"],
  "effects": ["read-only"],
  "inputs": [
    {
      "name": "query",
      "type": "string",
      "required": true
    }
  ],
  "outputs": {
    "summary": "string"
  }
}
```

Create two files **outside the repository workspace**:

Trusted entrypoint registry, for example `~/.config/mentorkit/security-gate-entrypoints.json`:

```json
{"recording":["inspect"]}
```

Request file, for example `~/.config/mentorkit/security-gate-request.json`:

```json
{
  "capability_id": "manual:security-gate",
  "odd_reference": ".mentorkit/odd/tasks/security-gate-manual.md",
  "inputs_by_capability": {
    "manual:security-gate": {
      "query": "inspect current repository"
    }
  }
}
```

On Linux/macOS, protect the directory and files:

```bash
chmod 700 ~/.config/mentorkit
chmod 600 ~/.config/mentorkit/security-gate-entrypoints.json
chmod 600 ~/.config/mentorkit/security-gate-request.json
```

On Windows, keep both files in your user profile and ensure their ACLs do not grant access to other users. Do not put credentials, tokens, passwords, or other secrets in the request.

## 2. Launch from an independently opened terminal

Run this from the repository root in a terminal that you control. Do not ask an agent or another process to launch it or type the challenge for you.

Set the two paths in environment variables:

**Linux/macOS**

```bash
export MENTORKIT_APPROVAL_REQUEST="$HOME/.config/mentorkit/security-gate-request.json"
export MENTORKIT_APPROVAL_REGISTRY="$HOME/.config/mentorkit/security-gate-entrypoints.json"
```

**Windows PowerShell**

```powershell
$env:MENTORKIT_APPROVAL_REQUEST = "$HOME\.config\mentorkit\security-gate-request.json"
$env:MENTORKIT_APPROVAL_REGISTRY = "$HOME\.config\mentorkit\security-gate-entrypoints.json"
```

Then save the following Python snippet as `security_gate_manual.py` in a temporary directory **outside the repository**:

```python
import json
import os
import sys
from pathlib import Path

root = Path.cwd().resolve(strict=True)
for import_root in (root / ".mentorkit", root):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from capabilities.broker import CapabilityApprovalBroker, load_approval_command
from capabilities.resolution import TrustedEntrypointRegistry
request_path = Path(os.environ["MENTORKIT_APPROVAL_REQUEST"]).expanduser()
registry_path = Path(os.environ["MENTORKIT_APPROVAL_REGISTRY"]).expanduser()

def validate_host_file(path):
    if path.is_symlink() or not path.is_file():
        raise SystemExit(f"Refusing non-regular or symlink host file: {path}")
    resolved = path.resolve(strict=True)
    if resolved.is_relative_to(root):
        raise SystemExit(f"Host file must be outside the workspace: {resolved}")
    if os.name != "nt":
        info = resolved.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise SystemExit(f"Host file must be user-owned and mode 0600 or stricter: {resolved}")
    return resolved

request_path = validate_host_file(request_path)
registry_path = validate_host_file(registry_path)
command = load_approval_command(request_path)
registry_data = json.loads(registry_path.read_text(encoding="utf-8"))
registry = TrustedEntrypointRegistry(registry_data)

if os.name == "nt":
    state_dir = Path(os.environ["LOCALAPPDATA"]) / "MentorKit" / "manual-security-gate"
else:
    state_base = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    state_dir = state_base / "mentorkit" / "manual-security-gate"

if state_dir.is_symlink() or state_dir.resolve(strict=False).is_relative_to(root):
    raise SystemExit("State directory must be a non-symlink path outside the workspace")
state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
if os.name != "nt":
    os.chmod(state_dir, 0o700)

print(f"State directory: {state_dir}")
broker = CapabilityApprovalBroker(
    project_root=root,
    catalog_dir=root / ".mentorkit" / "catalog" / "capabilities",
    entrypoints=registry,
    database=state_dir / "authorization.sqlite3",
)
try:
    result = broker.approve_and_record(command)
    print(f"Approval: {'APPROVED' if result.approval.approved else 'DENIED'}")
    print(f"ODD event: {result.approval.event.event_id}")
    if result.execution is None:
        sys.exit(2)
    print(f"Recording execution: {result.execution.status.value}")
    if result.execution.failure:
        print(f"Execution failure: {result.execution.failure.code.value}")
        sys.exit(3)
    print("Recorded invocations (entrypoint and field names only):")
    print(broker._recording_adapter.invocations)
    print("External effects: NONE")
finally:
    broker.close()
```

Execute the saved file from the repository root in that same terminal:

```bash
python /path/to/security_gate_manual.py
```

On Windows PowerShell, use the corresponding path:

```powershell
python $HOME\\security_gate_manual.py
```

The broker uses the real `CLIApprovalSurface`. Review the complete scope, declared permissions/effects, ODD objective, principal, expiry and plan digest. Approve only if they match the operation you intended by typing the exact `APPROVE <12-character-digest>` challenge. Any other input denies the request.

## 3. Expected results

- **Approve:** the terminal shows `MENTORKIT · SECURITY GATE` and `ACTION REVIEW`; the result reports `APPROVED` and `SUCCESS`; the recording adapter reports only the entrypoint key and input field names.
- **Deny:** run again and enter anything other than the exact challenge. The result must be `DENIED`; no recording invocation is produced.
- **Expiry:** do not approve within the displayed expiry window. The request must be denied and no invocation produced.
- **Integrity:** the SQLite event ledger remains verifiable; the authorization claim is consumed once. A second consumption must be rejected as replay (also covered by automated tests).
- **Redaction:** the raw input value must not appear in the rendered approval summary, event metadata, or execution result.

The request can be reused for the deny/expiry checks; each attempt creates a separate ODD decision event. Inspect the local database under the printed state directory if you need to verify the persisted ledger and claims.

## 4. Security boundaries

- This test validates an interactive terminal flow, not human identity proof. TTY checks cannot distinguish a person from a same-user process controlling a pseudo-terminal.
- The recording adapter is deliberately non-effecting. A successful result does not prove that any external operation occurred.
- The MCP server remains read-only; this procedure invokes the broker directly from a separately launched host process.
- Do not enable real adapters as a result of this test. They require a separate design and security review covering OS-level isolation/step-up, permission enforcement, effect verification, failure recovery, and idempotency.
