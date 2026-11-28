"""PostToolUse verification hook for D.U.M.-E (and optional globalEnforcement).

After a file write/edit, runs the auto-detected fast verifier for that file and
stores per-conversation verification results in state so `stop_verify_gate.py`
can ensure D.U.M.-E resolves any syntax/lint failures before finishing.

Strictly outputs `{}` on stdout per Antigravity's PostToolUse hook contract.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from detect_toolchain import verify_file
from mindspace_lib import (
    WRITE_TOOL_NAMES,
    detect_persona,
    emit_json,
    find_repo_root,
    get_verify_state_path,
    is_in_artifact_dir,
    load_repo_config,
    read_stdin_payload,
    resolve_cwd,
    resolve_tool_path,
)


def _load_state(path: Path) -> dict[str, Any]:
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("files"), dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {"files": {}}


def _save_state(path: Path, state: dict[str, Any]) -> None:
    try:
        path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except OSError:
        pass


def process_post_edit(payload: dict[str, Any]) -> None:
    """Verify edited files for D.U.M.-E (or opted-in globalEnforcement) and record status."""
    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        return

    tool_name = str(tool_call.get("name", "")).strip().lower()
    if tool_name not in WRITE_TOOL_NAMES:
        return

    # Skip if the tool call itself failed
    if payload.get("error"):
        return

    cwd = resolve_cwd(payload)
    repo_root = find_repo_root(cwd)
    config = load_repo_config(repo_root)
    persona = detect_persona(payload)

    if persona != "DUM-E" and not config.get("globalEnforcement"):
        return

    target = resolve_tool_path(tool_call, cwd)
    if target is None or is_in_artifact_dir(target, payload):
        return

    result = verify_file(target, repo_root)
    if result.get("status") == "skip":
        return

    conv_id = str(payload.get("conversationId", "default"))
    state_path = get_verify_state_path(conv_id)
    state = _load_state(state_path)
    state["persona"] = persona or "GLOBAL"
    state["files"][str(target)] = {
        "status": result["status"],
        "command": result["command"],
        "output": result["output"],
        "timestamp": time.time(),
    }
    _save_state(state_path, state)


def main() -> int:
    payload = read_stdin_payload()
    try:
        process_post_edit(payload)
    except Exception:
        # Never break the agent loop on unexpected verifier exceptions
        pass
    emit_json({})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
