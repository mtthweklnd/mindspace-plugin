"""PreToolUse lifecycle guardrails for Project MINDSPACE.

Enforces persona-scoped boundaries deterministically:
- J.A.R.V.I.S.: Read-only repo; blocks file writes & mutating commands; gates PR label/status writes.
- F.R.I.D.A.Y.: Writes allowed only to spec/doc paths; gates PR/issue comments; blocks git mutations.
- E.D.I.T.H.:   Writes & commits allowed only on sandbox/* or spike/* branches; never on main/staging.
- U:            Requires explicit confirmation (force_ask) before any file deletion command.
- Ultron:       "The Attic" sandbox — writes allowed solely in tests/adversarial/, docs/audits/, audits/,
                or artifactDirectoryPath; production code and git history remain strictly read-only.

Non-MINDSPACE sessions exit 0 with empty stdout to defer to Antigravity's native permission policy.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from mindspace_lib import (
    COMMAND_TOOL_NAMES,
    WRITE_TOOL_NAMES,
    detect_persona,
    emit_json,
    extract_tool_call,
    find_repo_root,
    get_command_line,
    get_git_branch,
    is_claude_code_payload,
    is_in_artifact_dir,
    is_path_allowed,
    load_repo_config,
    read_stdin_payload,
    resolve_cwd,
    resolve_tool_path,
)

# Command classification patterns (evaluated case-insensitively where appropriate)
GIT_MUTATION_RE = re.compile(
    r"\bgit\s+(?:commit|push|reset|checkout|switch|merge|rebase|cherry-pick|revert|clean|rm|mv|add|stash\s+(?:drop|pop|apply)|branch\s+-[dDmM])\b",
    re.IGNORECASE,
)

FILE_DELETION_RE = re.compile(
    r"(?:^|[;&|]\s*)(?:rm|del|erase|rmdir|rd|unlink|remove-item|ri)\b"
    r"|\bgit\s+rm\b"
    r"|\b(?:os\.remove|os\.unlink|shutil\.rmtree)\s*\("
    r"|\.unlink\s*\(",
    re.IGNORECASE,
)

SHELL_MUTATION_RE = re.compile(
    r"(?:^|[;&|]\s*)(?:rm|del|erase|rmdir|rd|unlink|remove-item|ri|mv|move-item|cp|copy-item|touch|new-item|set-content|add-content|out-file|tee)\b"
    r"|\bsed\s+(?:-[a-zA-Z]*i|--in-place)\b"
    r"|\bperl\s+-[a-zA-Z]*i\b"
    r"|\b(?:npm|pnpm|yarn)\s+(?:install|add|remove|uninstall|update)\b"
    r"|\b(?:pip|pip3|uv\s+pip)\s+(?:install|uninstall)\b"
    r"|\bcargo\s+(?:add|remove)\b",
    re.IGNORECASE,
)

JARVIS_PR_WRITE_RE = re.compile(
    r"\bgh\s+pr\s+(?:edit|review|comment|checks)\b.*\b(?:--add-label|--remove-label|--body|--approve|--request-changes|--comment)\b"
    r"|\bgh\s+pr\s+edit\b"
    r"|\bgh\s+api\b.*(?:-X|--method)\s*(?:POST|PATCH|PUT|DELETE)\b",
    re.IGNORECASE,
)

FRIDAY_PR_COMMENT_RE = re.compile(
    r"\bgh\s+(?:pr|issue)\s+(?:review|comment)\b",
    re.IGNORECASE,
)

QUOTED_SEGMENT_RE = re.compile(r"""'[^']*'|"[^"]*" """)
REDIRECT_RE = re.compile(r"(?<![0-9&\-=<>])>{1,2}(?!\s*&|\s*/dev/null\b|\s*NUL\b|=)", re.IGNORECASE)


def _has_file_redirection(command: str) -> bool:
    """Detect unquoted shell file redirection (> or >>), ignoring 2>&1 and comparisons."""
    stripped = re.sub(r"'[^']*'|\"[^\"]*\"", " ", command)
    return bool(REDIRECT_RE.search(stripped))


def _is_protected_branch(branch: str, config: dict[str, Any]) -> bool:
    lower = branch.lower()
    protected = {b.lower() for b in config.get("protectedBranches", [])}
    if lower in protected:
        return True
    for prefix in config.get("protectedBranchPrefixes", []):
        if lower.startswith(prefix.lower()):
            return True
    return False


def _is_sandbox_branch(branch: str, config: dict[str, Any]) -> bool:
    lower = branch.lower()
    return any(lower.startswith(p.lower()) for p in config.get("sandboxBranchPrefixes", []))


def _deny(reason: str, claude_code: bool = False) -> dict[str, Any]:
    if claude_code:
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }
    return {"decision": "deny", "reason": reason}


def _force_ask(reason: str, claude_code: bool = False) -> dict[str, Any]:
    if claude_code:
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "ask",
                "permissionDecisionReason": reason,
            }
        }
    return {"decision": "force_ask", "reason": reason}


def evaluate_pre_tool(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Evaluate a PreToolUse payload (Antigravity or Claude Code).

    Returns a decision dict to emit, or None for clean passthrough.
    """
    extracted = extract_tool_call(payload)
    if extracted is None:
        return None

    tool_name, tool_args = extracted
    claude_code = is_claude_code_payload(payload)
    cwd = resolve_cwd(payload)
    repo_root = find_repo_root(cwd)
    config = load_repo_config(repo_root)
    persona = detect_persona(payload)

    is_write_tool = tool_name in WRITE_TOOL_NAMES
    is_cmd_tool = tool_name in COMMAND_TOOL_NAMES

    if not persona:
        # Optional opt-in repo-wide branch guard; disabled by default so normal sessions are untouched.
        if config.get("globalEnforcement") and is_write_tool:
            target = resolve_tool_path(tool_args, cwd)
            if target and not is_in_artifact_dir(target, payload):
                branch = get_git_branch(cwd)
                if branch and _is_protected_branch(branch, config):
                    return _force_ask(
                        f"MINDSPACE globalEnforcement: writing to protected branch '{branch}' requires confirmation.",
                        claude_code=claude_code,
                    )
        return None

    artifact_dir = payload.get("artifactDirectoryPath")
    artifact_dir_str = artifact_dir if isinstance(artifact_dir, str) else None

    # ------------------------------------------------------------------
    # J.A.R.V.I.S. — Read-only repo; gated PR checks/labels
    # ------------------------------------------------------------------
    if persona == "JARVIS":
        if is_write_tool:
            target = resolve_tool_path(tool_args, cwd)
            if target and is_in_artifact_dir(target, payload):
                return None
            return _deny(
                "J.A.R.V.I.S. guardrail: repository access is strictly read-only. "
                "Report required changes in your Gatekeeper Verdict rather than editing files.",
                claude_code=claude_code,
            )
        if is_cmd_tool:
            cmd = get_command_line(tool_args)
            if JARVIS_PR_WRITE_RE.search(cmd):
                return _force_ask(
                    "J.A.R.V.I.S. requests confirmation to update PR status checks or blocking labels.",
                    claude_code=claude_code,
                )
            if GIT_MUTATION_RE.search(cmd) or SHELL_MUTATION_RE.search(cmd) or _has_file_redirection(cmd):
                return _deny(
                    "J.A.R.V.I.S. guardrail: mutating shell commands are blocked. "
                    "Use read-only inspection, linters, typecheckers, or test runners only.",
                    claude_code=claude_code,
                )
        return None

    # ------------------------------------------------------------------
    # F.R.I.D.A.Y. — Spec/doc writes only; gated PR review comments
    # ------------------------------------------------------------------
    if persona == "FRIDAY":
        if is_write_tool:
            target = resolve_tool_path(tool_args, cwd)
            if target is None:
                return _deny(
                    "F.R.I.D.A.Y. guardrail: could not resolve target path for write verification.",
                    claude_code=claude_code,
                )
            if not is_path_allowed(target, repo_root, artifact_dir_str, config.get("specPaths", [])):
                return _deny(
                    f"F.R.I.D.A.Y. guardrail: source code is read-only ({target.name}). "
                    f"Write access is limited to specification/doc paths: {', '.join(config.get('specPaths', []))}.",
                    claude_code=claude_code,
                )
        elif is_cmd_tool:
            cmd = get_command_line(tool_args)
            if FRIDAY_PR_COMMENT_RE.search(cmd):
                return _force_ask(
                    "F.R.I.D.A.Y. requests confirmation before posting a PR or issue review comment.",
                    claude_code=claude_code,
                )
            if GIT_MUTATION_RE.search(cmd) or FILE_DELETION_RE.search(cmd):
                return _deny(
                    "F.R.I.D.A.Y. guardrail: repository git mutations and file deletions are not permitted.",
                    claude_code=claude_code,
                )
        return None

    # ------------------------------------------------------------------
    # E.D.I.T.H. — Strictly isolated sandbox/* or spike/* branches
    # ------------------------------------------------------------------
    if persona == "EDITH":
        if is_write_tool:
            target = resolve_tool_path(tool_args, cwd)
            if target and is_in_artifact_dir(target, payload):
                return None
            branch = get_git_branch(cwd)
            if branch is None:
                return _deny(
                    "E.D.I.T.H. guardrail: no active git repository detected. "
                    "Initialize git and switch to a 'sandbox/*' or 'spike/*' branch before prototyping.",
                    claude_code=claude_code,
                )
            if _is_protected_branch(branch, config) or not _is_sandbox_branch(branch, config):
                prefixes = ", ".join(config.get("sandboxBranchPrefixes", []))
                return _deny(
                    f"E.D.I.T.H. guardrail: writes are forbidden on branch '{branch}'. "
                    f"Create or switch to an isolated branch ({prefixes}) before editing files.",
                    claude_code=claude_code,
                )
        elif is_cmd_tool:
            cmd = get_command_line(tool_args)
            # Block pushing to protected branches
            if re.search(r"\bgit\s+push\b", cmd, re.IGNORECASE):
                protected_pat = "|".join(
                    re.escape(b) for b in config.get("protectedBranches", [])
                )
                if protected_pat and re.search(rf"\b(?:{protected_pat})\b", cmd, re.IGNORECASE):
                    return _deny(
                        "E.D.I.T.H. guardrail: pushing to a protected branch is forbidden.",
                        claude_code=claude_code,
                    )
                branch = get_git_branch(cwd)
                if not branch or not _is_sandbox_branch(branch, config):
                    return _deny(
                        f"E.D.I.T.H. guardrail: cannot push from non-sandbox branch '{branch or 'unknown'}'.",
                        claude_code=claude_code,
                    )
            # Block commits on protected or non-sandbox branches
            if re.search(r"\bgit\s+commit\b", cmd, re.IGNORECASE):
                branch = get_git_branch(cwd)
                if not branch or _is_protected_branch(branch, config) or not _is_sandbox_branch(branch, config):
                    return _deny(
                        f"E.D.I.T.H. guardrail: commits are forbidden on branch '{branch or 'unknown'}'. "
                        "Switch to a 'sandbox/*' or 'spike/*' branch first.",
                        claude_code=claude_code,
                    )
        return None

    # ------------------------------------------------------------------
    # U — Hygiene & docs; mandatory sign-off on file deletions
    # ------------------------------------------------------------------
    if persona == "U":
        if is_cmd_tool:
            cmd = get_command_line(tool_args)
            if FILE_DELETION_RE.search(cmd):
                return _force_ask(
                    "U guardrail: file deletion requires explicit human or J.A.R.V.I.S. sign-off. "
                    f"Review command before proceeding: {cmd.strip()[:200]}",
                    claude_code=claude_code,
                )
        return None

    # ------------------------------------------------------------------
    # Ultron — "The Attic" sandbox (tests/adversarial/* & docs/audits/*)
    # ------------------------------------------------------------------
    if persona == "ULTRON":
        if is_write_tool:
            target = resolve_tool_path(tool_args, cwd)
            if target is None:
                return _deny(
                    "The Attic guardrail: could not resolve target path for Ultron write check.",
                    claude_code=claude_code,
                )
            if not is_path_allowed(target, repo_root, artifact_dir_str, config.get("atticPaths", [])):
                return _deny(
                    f"The Attic guardrail: Ultron cannot modify production code ({target}). "
                    f"Writes are restricted solely to: {', '.join(config.get('atticPaths', []))}.",
                    claude_code=claude_code,
                )
        elif is_cmd_tool:
            cmd = get_command_line(tool_args)
            if GIT_MUTATION_RE.search(cmd):
                return _deny(
                    "The Attic guardrail: Ultron cannot modify git history or switch branches.",
                    claude_code=claude_code,
                )
            if SHELL_MUTATION_RE.search(cmd) or _has_file_redirection(cmd):
                return _deny(
                    "The Attic guardrail: Ultron cannot mutate files via shell commands. "
                    "Use file write/edit tools inside tests/adversarial/ or docs/audits/ and run tests read-only.",
                    claude_code=claude_code,
                )
        return None

    # D.U.M.-E relies on PostToolUse + Stop verification hooks; allow normal writes/commands.
    return None


def main() -> int:
    payload = read_stdin_payload()
    decision = evaluate_pre_tool(payload)
    if decision is not None:
        emit_json(decision)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
