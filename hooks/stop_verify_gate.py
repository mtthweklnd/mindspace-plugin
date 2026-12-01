"""Stop lifecycle verification gate for D.U.M.-E.

Blocks D.U.M.-E from ending a turn while any modified file has a failing
post-edit verification record. Guards against infinite loops by honoring
`continuationActive` and non-normal termination reasons.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from mindspace_lib import (
    detect_persona,
    emit_json,
    find_repo_root,
    get_verify_state_path,
    is_claude_code_payload,
    load_repo_config,
    read_stdin_payload,
    resolve_cwd,
    resolve_session_id,
)


def _allow_stop(claude_code: bool) -> dict[str, Any]:
    return {} if claude_code else {"decision": "stop"}


def _block_stop(reason: str, claude_code: bool) -> dict[str, Any]:
    if claude_code:
        return {"decision": "block", "reason": reason}
    return {"decision": "continue", "reason": reason}


def evaluate_stop(payload: dict[str, Any]) -> dict[str, Any]:
    """Return a Stop/SubagentStop hook decision for Antigravity or Claude Code."""
    claude_code = is_claude_code_payload(payload)

    # Never block abnormal stops or already-continued turns (prevents infinite loops).
    if payload.get("continuationActive") or payload.get("stop_hook_active"):
        return _allow_stop(claude_code)

    if not claude_code:
        termination_reason = str(payload.get("terminationReason", "NO_TOOL_CALL"))
        if termination_reason and termination_reason != "NO_TOOL_CALL":
            return _allow_stop(claude_code)

    cwd = resolve_cwd(payload)
    repo_root = find_repo_root(cwd)
    config = load_repo_config(repo_root)
    persona = detect_persona(payload)

    if persona != "DUM-E" and not config.get("globalEnforcement"):
        return _allow_stop(claude_code)

    conv_id = resolve_session_id(payload)
    state_path = get_verify_state_path(conv_id)
    if not state_path.is_file():
        return _allow_stop(claude_code)

    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _allow_stop(claude_code)

    files = state.get("files") if isinstance(state, dict) else None
    if not isinstance(files, dict):
        return _allow_stop(claude_code)

    failures: list[str] = []
    for file_path, info in files.items():
        if isinstance(info, dict) and info.get("status") == "fail":
            cmd = info.get("command", "verifier")
            output = str(info.get("output", "")).strip()
            snippet = output[:600] if output else "(no diagnostic output)"
            failures.append(f"- {file_path} [{cmd}]:\n{snippet}")

    if failures:
        detail = "\n".join(failures)
        return _block_stop(
            (
                "D.U.M.-E post-edit verification failed for one or more modified files:\n"
                f"{detail}\n"
                "Fix these verification errors and re-save/re-verify before completing."
            ),
            claude_code=claude_code,
        )

    # All tracked edits passed; clean up state file.
    try:
        state_path.unlink(missing_ok=True)
    except OSError:
        pass
    return _allow_stop(claude_code)


def main() -> int:
    payload = read_stdin_payload()
    emit_json(evaluate_stop(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
