"""Shared utilities for Project MINDSPACE lifecycle hooks.

Standard-library-only, cross-platform helpers for:
- Detecting the active MINDSPACE persona for a conversation
- Loading optional repository-level `.mindspace.json` overrides
- Resolving and validating target file paths against sandbox rules
- Querying git branch and repository root safely
- Reading/writing per-conversation hook verification state
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

PERSONA_TAG_RE = re.compile(
    r"^\s*\[MINDSPACE:(JARVIS|FRIDAY|EDITH|DUM-E|U|ULTRON)\]",
    re.IGNORECASE,
)

VALID_PERSONAS = frozenset({"JARVIS", "FRIDAY", "EDITH", "DUM-E", "U", "ULTRON"})

WRITE_TOOL_NAMES = frozenset(
    {
        # Antigravity write/edit tools
        "write_file",
        "edit_file",
        "write_to_file",
        "replace_file_content",
        "multi_replace_file_content",
        # Claude Code write/edit tools
        "write",
        "edit",
        "multiedit",
        "notebookedit",
    }
)

COMMAND_TOOL_NAMES = frozenset({"run_command", "bash"})

CLAUDE_CODE_PAYLOAD_KEYS = frozenset(
    {
        "hook_event_name",
        "tool_name",
        "tool_input",
        "session_id",
        "transcript_path",
        "stop_hook_active",
        "agent_type",
        "agent_id",
    }
)

DEFAULT_CONFIG: dict[str, Any] = {
    "protectedBranches": ["main", "master", "staging", "production"],
    "protectedBranchPrefixes": ["release/"],
    "sandboxBranchPrefixes": ["sandbox/", "spike/"],
    "atticPaths": ["tests/adversarial/", "docs/audits/", "audits/"],
    "specPaths": ["docs/", "specs/", "*.md"],
    "verifyCommands": {},
    "globalEnforcement": False,
}


def read_stdin_payload() -> dict[str, Any]:
    """Read and parse the JSON payload sent to stdin by Antigravity hooks."""
    raw = sys.stdin.read()
    if not raw or not raw.strip():
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def emit_json(data: dict[str, Any]) -> None:
    """Write a JSON response object to stdout."""
    sys.stdout.write(json.dumps(data))
    sys.stdout.flush()


def is_claude_code_payload(payload: dict[str, Any]) -> bool:
    """Return True when the hook payload follows Claude Code's stdin schema."""
    if (
        "toolCall" in payload
        or "conversationId" in payload
        or "continuationActive" in payload
    ):
        return False
    return any(key in payload for key in CLAUDE_CODE_PAYLOAD_KEYS)


def extract_tool_call(payload: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """Extract normalized `(tool_name_lower, args_dict)` for Antigravity or Claude Code."""
    tool_call = payload.get("toolCall")
    if isinstance(tool_call, dict):
        name = str(tool_call.get("name", "")).strip().lower()
        args = tool_call.get("args")
        return (name, args if isinstance(args, dict) else {}) if name else None

    tool_name = payload.get("tool_name")
    if isinstance(tool_name, str) and tool_name.strip():
        args = payload.get("tool_input")
        return (tool_name.strip().lower(), args if isinstance(args, dict) else {})

    return None


def _extract_tag(text: Any) -> str | None:
    if not isinstance(text, str) or not text:
        return None
    match = PERSONA_TAG_RE.match(text)
    if match:
        return match.group(1).upper()
    return None


def _normalize_agent_type(agent_type: Any) -> str | None:
    """Map Claude Code `agent_type` (e.g. `mindspace:ultron` or `ultron`) to a persona."""
    if not isinstance(agent_type, str) or not agent_type.strip():
        return None
    candidate = agent_type.strip().rsplit(":", 1)[-1].upper()
    return candidate if candidate in VALID_PERSONAS else None


def _extract_claude_message_text(content: Any) -> str | None:
    """Extract plain text from a Claude Code transcript message content field."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                text = block.get("text")
                if isinstance(text, str):
                    parts.append(text)
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(parts) if parts else None
    return None


def detect_persona(payload: dict[str, Any]) -> str | None:
    """Identify the active MINDSPACE persona for this hook event.

    Checks (in order):
    1. Claude Code `agent_type` field (e.g. `ultron` or `mindspace:ultron`).
    2. First user message in `transcriptPath` (Antigravity) or `transcript_path`
       (Claude Code) — stable across multi-turn subagent runs and immune to
       casual mentions in later turns.
    3. `lastUserInput` in the payload (covers turn 0 before transcript flush
       and direct unit tests).
    4. Explicit `MINDSPACE_PERSONA` environment variable (testing/debug).

    Returns canonical uppercase persona name or None for normal sessions.
    """
    agent_persona = _normalize_agent_type(payload.get("agent_type"))
    if agent_persona:
        return agent_persona

    transcript_path = payload.get("transcriptPath") or payload.get("transcript_path")
    if isinstance(transcript_path, str) and transcript_path:
        path = Path(transcript_path)
        if path.is_file():
            try:
                with path.open("r", encoding="utf-8", errors="replace") as fh:
                    for idx, line in enumerate(fh):
                        if idx >= 50:
                            break
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            step = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if not isinstance(step, dict):
                            continue
                        step_type = str(step.get("type", "")).upper()
                        if step_type == "USER_INPUT":
                            tag = _extract_tag(step.get("content"))
                            # Only inspect the very first USER_INPUT of the conversation.
                            if tag:
                                return tag
                            break
                        if step_type == "USER":
                            message = step.get("message")
                            if (
                                isinstance(message, dict)
                                and str(message.get("role", "")).lower() == "user"
                            ):
                                text = _extract_claude_message_text(message.get("content"))
                                tag = _extract_tag(text)
                                if tag:
                                    return tag
                                break
            except OSError:
                pass

    tag = _extract_tag(payload.get("lastUserInput"))
    if tag:
        return tag

    env_persona = os.environ.get("MINDSPACE_PERSONA", "").strip().upper()
    if env_persona in VALID_PERSONAS:
        return env_persona

    return None


def resolve_cwd(payload: dict[str, Any]) -> Path:
    """Resolve the agent's working directory from hook payload."""
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd.strip():
        return Path(cwd).resolve()
    workspaces = payload.get("workspacePaths")
    if isinstance(workspaces, list) and workspaces and isinstance(workspaces[0], str):
        return Path(workspaces[0]).resolve()
    return Path.cwd().resolve()


def find_repo_root(start_dir: Path) -> Path:
    """Find the git repository root for `start_dir`, falling back to `start_dir`."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=str(start_dir),
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return Path(proc.stdout.strip()).resolve()
    except (OSError, subprocess.SubprocessError):
        pass
    return start_dir.resolve()


def get_git_branch(cwd: Path) -> str | None:
    """Return the active git branch name, or None if not in a git repository."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
        # Handle brand-new git repo with unborn HEAD (no commits yet)
        sym = subprocess.run(
            ["git", "symbolic-ref", "--short", "HEAD"],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if sym.returncode == 0 and sym.stdout.strip():
            return sym.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def load_repo_config(repo_root: Path) -> dict[str, Any]:
    """Load optional `<repo_root>/.mindspace.json` merged over defaults."""
    config = dict(DEFAULT_CONFIG)
    config["verifyCommands"] = dict(DEFAULT_CONFIG["verifyCommands"])
    cfg_path = repo_root / ".mindspace.json"
    if cfg_path.is_file():
        try:
            loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                for key in (
                    "protectedBranches",
                    "protectedBranchPrefixes",
                    "sandboxBranchPrefixes",
                    "atticPaths",
                    "specPaths",
                ):
                    if isinstance(loaded.get(key), list):
                        config[key] = [str(item) for item in loaded[key]]
                if isinstance(loaded.get("verifyCommands"), dict):
                    config["verifyCommands"] = {
                        str(k).lower(): str(v)
                        for k, v in loaded["verifyCommands"].items()
                    }
                if isinstance(loaded.get("globalEnforcement"), bool):
                    config["globalEnforcement"] = loaded["globalEnforcement"]
        except (OSError, json.JSONDecodeError):
            pass
    return config


def resolve_tool_path(tool_call: dict[str, Any], cwd: Path) -> Path | None:
    """Extract and resolve the target file path from a write/edit tool call or args dict."""
    args = tool_call.get("args") if isinstance(tool_call.get("args"), dict) else tool_call
    if not isinstance(args, dict):
        return None
    for key in ("Path", "TargetFile", "AbsolutePath", "path", "file_path", "notebook_path"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            candidate = Path(val.strip())
            if not candidate.is_absolute():
                candidate = cwd / candidate
            return candidate.resolve(strict=False)
    return None


def get_command_line(tool_call: dict[str, Any]) -> str:
    """Extract the shell command string from a `run_command`/`Bash` tool call or args dict."""
    args = tool_call.get("args") if isinstance(tool_call.get("args"), dict) else tool_call
    if not isinstance(args, dict):
        return ""
    for key in ("CommandLine", "command", "Command"):
        val = args.get(key)
        if isinstance(val, str):
            return val
    return ""


def _is_subpath(child: Path, parent: Path) -> bool:
    """Return True if `child` is equal to or inside `parent` (OS case-safe)."""
    try:
        child_norm = Path(os.path.normcase(str(child.resolve(strict=False))))
        parent_norm = Path(os.path.normcase(str(parent.resolve(strict=False))))
        child_norm.relative_to(parent_norm)
        return True
    except ValueError:
        return False


def is_in_artifact_dir(target: Path, payload: dict[str, Any]) -> bool:
    """Return True if `target` resides inside the conversation artifact directory."""
    artifact_dir = payload.get("artifactDirectoryPath")
    if isinstance(artifact_dir, str) and artifact_dir.strip():
        return _is_subpath(target, Path(artifact_dir.strip()))
    return False


def is_path_allowed(
    target: Path,
    repo_root: Path,
    artifact_dir: str | None,
    patterns: list[str],
) -> bool:
    """Check whether `target` falls inside `artifact_dir` or matches `patterns`.

    All paths are fully resolved before matching so `..` traversal cannot escape
    the allowed directories.
    """
    resolved_target = target.resolve(strict=False)
    if artifact_dir and _is_subpath(resolved_target, Path(artifact_dir)):
        return True

    resolved_root = repo_root.resolve(strict=False)
    if not _is_subpath(resolved_target, resolved_root):
        return False

    rel = Path(os.path.normcase(str(resolved_target))).relative_to(
        Path(os.path.normcase(str(resolved_root)))
    )
    rel_posix = rel.as_posix()
    basename = rel.name

    for raw_pattern in patterns:
        pat = raw_pattern.replace("\\", "/").lstrip("./")
        pat_cmp = pat.lower() if os.name == "nt" else pat
        rel_cmp = rel_posix.lower() if os.name == "nt" else rel_posix
        base_cmp = basename.lower() if os.name == "nt" else basename

        if pat_cmp.endswith("/"):
            prefix = pat_cmp.rstrip("/")
            if rel_cmp == prefix or rel_cmp.startswith(prefix + "/"):
                return True
        elif "/" in pat_cmp:
            if fnmatch.fnmatch(rel_cmp, pat_cmp):
                return True
            # Also support `dir/**` matching nested files
            if pat_cmp.endswith("/**"):
                prefix = pat_cmp[:-3].rstrip("/")
                if rel_cmp == prefix or rel_cmp.startswith(prefix + "/"):
                    return True
        else:
            if fnmatch.fnmatch(base_cmp, pat_cmp) or fnmatch.fnmatch(rel_cmp, pat_cmp):
                return True

    return False


def resolve_session_id(payload: dict[str, Any]) -> str:
    """Resolve a stable per-conversation or per-subagent identifier for hook state."""
    for key in ("conversationId", "agent_id", "session_id"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return "default"


def get_state_dir() -> Path:
    """Return a writable directory for per-conversation verification state."""
    plugin_data = (
        os.environ.get("PLUGIN_DATA", "").strip()
        or os.environ.get("CLAUDE_PLUGIN_DATA", "").strip()
    )
    base = Path(plugin_data) if plugin_data else Path(tempfile.gettempdir()) / "mindspace-plugin"
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_verify_state_path(conversation_id: str) -> Path:
    """Return the JSON state file path for a given conversation ID."""
    safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", conversation_id or "default")
    return get_state_dir() / f"verify-{safe_id}.json"
