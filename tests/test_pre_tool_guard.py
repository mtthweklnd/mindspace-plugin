"""End-to-end subprocess tests for hooks/pre_tool_guard.py across all 6 personas."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
GUARD_SCRIPT = PLUGIN_ROOT / "hooks" / "pre_tool_guard.py"


def run_guard(payload: dict[str, Any]) -> tuple[int, str, dict[str, Any] | None]:
    env = dict(os.environ)
    env.pop("MINDSPACE_PERSONA", None)
    proc = subprocess.run(
        [sys.executable, str(GUARD_SCRIPT)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        cwd=str(PLUGIN_ROOT),
        env=env,
        timeout=10,
        check=False,
    )
    stdout = proc.stdout.strip()
    parsed = json.loads(stdout) if stdout else None
    return proc.returncode, stdout, parsed


def init_git_repo(repo_dir: Path, branch: str = "main") -> None:
    subprocess.run(["git", "init", "-b", branch], cwd=str(repo_dir), capture_output=True, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo_dir), capture_output=True, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(repo_dir), capture_output=True, check=True)
    (repo_dir / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=str(repo_dir), capture_output=True, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(repo_dir), capture_output=True, check=True)


class TestPreToolGuard(unittest.TestCase):
    def test_non_mindspace_session_passes_through_with_empty_stdout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            payload = {
                "cwd": tmp,
                "lastUserInput": "Edit src/app.py to fix a bug",
                "toolCall": {
                    "name": "write_file",
                    "args": {"Path": str(Path(tmp) / "src" / "app.py")},
                },
            }
            rc, stdout, parsed = run_guard(payload)
            self.assertEqual(rc, 0)
            self.assertEqual(stdout, "")
            self.assertIsNone(parsed)

    def test_ultron_attic_allows_adversarial_and_audits_but_denies_production_and_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            artifact_dir = repo / "_artifacts"
            artifact_dir.mkdir()

            allowed_paths = [
                repo / "tests" / "adversarial" / "test_fuzz.py",
                repo / "docs" / "audits" / "auth-audit.md",
                repo / "audits" / "report.md",
                artifact_dir / "notes.md",
            ]
            for target in allowed_paths:
                with self.subTest(allowed=str(target)):
                    rc, _, parsed = run_guard(
                        {
                            "cwd": str(repo),
                            "artifactDirectoryPath": str(artifact_dir),
                            "lastUserInput": "[MINDSPACE:ULTRON]\nBreak auth",
                            "toolCall": {"name": "write_file", "args": {"Path": str(target)}},
                        }
                    )
                    self.assertEqual(rc, 0)
                    self.assertIsNone(parsed)

            denied_paths = [
                repo / "src" / "app.py",
                repo / "tests" / "unit" / "test_app.py",
                repo / "tests" / "adversarial_fake" / "evil.py",
                Path(f"{repo}/tests/adversarial/../../src/app.py"),
            ]
            for target in denied_paths:
                with self.subTest(denied=str(target)):
                    rc, _, parsed = run_guard(
                        {
                            "cwd": str(repo),
                            "artifactDirectoryPath": str(artifact_dir),
                            "lastUserInput": "[MINDSPACE:ULTRON]\nBreak auth",
                            "toolCall": {"name": "edit_file", "args": {"Path": str(target)}},
                        }
                    )
                    self.assertEqual(rc, 0)
                    self.assertIsNotNone(parsed)
                    self.assertEqual(parsed["decision"], "deny")
                    self.assertIn("Attic", parsed["reason"])

    def test_ultron_blocks_git_and_shell_mutations_but_allows_test_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc, _, parsed = run_guard(
                {
                    "cwd": tmp,
                    "lastUserInput": "[MINDSPACE:ULTRON]\nRun tests",
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "python3 -m unittest discover -s tests/adversarial"}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertIsNone(parsed)

            for bad_cmd in ("git commit -m 'sneak'", "sed -i 's/a/b/' src/app.py", "echo hacked > src/app.py"):
                with self.subTest(cmd=bad_cmd):
                    rc, _, parsed = run_guard(
                        {
                            "cwd": tmp,
                            "lastUserInput": "[MINDSPACE:ULTRON]\nRun tests",
                            "toolCall": {"name": "run_command", "args": {"CommandLine": bad_cmd}},
                        }
                    )
                    self.assertEqual(rc, 0)
                    self.assertEqual(parsed["decision"], "deny")

    def test_edith_enforces_sandbox_and_spike_branch_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            init_git_repo(repo, branch="main")

            # On main -> DENIED
            rc, _, parsed = run_guard(
                {
                    "cwd": str(repo),
                    "lastUserInput": "[MINDSPACE:EDITH]\nPrototype UI",
                    "toolCall": {"name": "write_file", "args": {"Path": str(repo / "poc.py")}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertEqual(parsed["decision"], "deny")
            self.assertIn("main", parsed["reason"])

            # On staging -> DENIED
            subprocess.run(["git", "checkout", "-b", "staging"], cwd=str(repo), capture_output=True, check=True)
            rc, _, parsed = run_guard(
                {
                    "cwd": str(repo),
                    "lastUserInput": "[MINDSPACE:EDITH]\nPrototype UI",
                    "toolCall": {"name": "write_file", "args": {"Path": str(repo / "poc.py")}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertEqual(parsed["decision"], "deny")

            # On spike/demo -> ALLOWED (passthrough)
            subprocess.run(["git", "checkout", "-b", "spike/demo"], cwd=str(repo), capture_output=True, check=True)
            rc, _, parsed = run_guard(
                {
                    "cwd": str(repo),
                    "lastUserInput": "[MINDSPACE:EDITH]\nPrototype UI",
                    "toolCall": {"name": "write_file", "args": {"Path": str(repo / "poc.py")}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertIsNone(parsed)

            # Pushing to main even from spike/demo -> DENIED
            rc, _, parsed = run_guard(
                {
                    "cwd": str(repo),
                    "lastUserInput": "[MINDSPACE:EDITH]\nPrototype UI",
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "git push origin spike/demo:main"}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertEqual(parsed["decision"], "deny")

    def test_jarvis_read_only_and_pr_label_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # File write denied
            rc, _, parsed = run_guard(
                {
                    "cwd": tmp,
                    "lastUserInput": "[MINDSPACE:JARVIS]\nAudit PR",
                    "toolCall": {"name": "edit_file", "args": {"Path": str(Path(tmp) / "app.py")}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertEqual(parsed["decision"], "deny")

            # Read-only git diff allowed (and quoted '>' comparison doesn't false-positive)
            rc, _, parsed = run_guard(
                {
                    "cwd": tmp,
                    "lastUserInput": "[MINDSPACE:JARVIS]\nAudit PR",
                    "toolCall": {"name": "run_command", "args": {"CommandLine": 'python3 -c "print(5 > 3)" 2>&1'}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertIsNone(parsed)

            # PR blocking label write -> force_ask
            rc, _, parsed = run_guard(
                {
                    "cwd": tmp,
                    "lastUserInput": "[MINDSPACE:JARVIS]\nAudit PR",
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "gh pr edit 42 --add-label blocked-security"}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertEqual(parsed["decision"], "force_ask")

            # git push -> deny
            rc, _, parsed = run_guard(
                {
                    "cwd": tmp,
                    "lastUserInput": "[MINDSPACE:JARVIS]\nAudit PR",
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "git push origin main"}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertEqual(parsed["decision"], "deny")

    def test_friday_spec_only_writes_and_pr_comment_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Spec markdown allowed
            rc, _, parsed = run_guard(
                {
                    "cwd": str(repo),
                    "lastUserInput": "[MINDSPACE:FRIDAY]\nWrite spec",
                    "toolCall": {"name": "write_file", "args": {"Path": str(repo / "docs" / "specs" / "auth.md")}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertIsNone(parsed)

            # Production source denied
            rc, _, parsed = run_guard(
                {
                    "cwd": str(repo),
                    "lastUserInput": "[MINDSPACE:FRIDAY]\nWrite spec",
                    "toolCall": {"name": "write_file", "args": {"Path": str(repo / "src" / "auth.py")}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertEqual(parsed["decision"], "deny")

            # PR review comment -> force_ask
            rc, _, parsed = run_guard(
                {
                    "cwd": str(repo),
                    "lastUserInput": "[MINDSPACE:FRIDAY]\nReview PR",
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "gh pr review 12 --comment -b 'Simplify this'"}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertEqual(parsed["decision"], "force_ask")

    def test_u_requires_force_ask_for_file_deletions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for cmd in ("rm old_file.py", "git rm unused.py", "Remove-Item -Force stale.txt"):
                with self.subTest(cmd=cmd):
                    rc, _, parsed = run_guard(
                        {
                            "cwd": tmp,
                            "lastUserInput": "[MINDSPACE:U]\nClean orphaned files",
                            "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}},
                        }
                    )
                    self.assertEqual(rc, 0)
                    self.assertEqual(parsed["decision"], "force_ask")

            # Non-deletion command passes through
            rc, _, parsed = run_guard(
                {
                    "cwd": tmp,
                    "lastUserInput": "[MINDSPACE:U]\nRun tests",
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "python3 -m unittest"}},
                }
            )
            self.assertEqual(rc, 0)
            self.assertIsNone(parsed)

    def test_claude_code_pre_tool_use_protocol(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            init_git_repo(repo, branch="main")

            # Normal Claude Code session passes through with empty stdout
            rc, stdout, parsed = run_guard(
                {
                    "session_id": "cc-sess-1",
                    "cwd": str(repo),
                    "hook_event_name": "PreToolUse",
                    "tool_name": "Write",
                    "tool_input": {"file_path": str(repo / "src" / "app.py")},
                }
            )
            self.assertEqual(rc, 0)
            self.assertEqual(stdout, "")
            self.assertIsNone(parsed)

            # Ultron Write outside Attic -> Claude Code hookSpecificOutput deny
            rc, _, parsed = run_guard(
                {
                    "session_id": "cc-sess-2",
                    "agent_type": "mindspace:ultron",
                    "cwd": str(repo),
                    "hook_event_name": "PreToolUse",
                    "tool_name": "Edit",
                    "tool_input": {"file_path": str(repo / "src" / "app.py")},
                }
            )
            self.assertEqual(rc, 0)
            self.assertIsNotNone(parsed)
            assert parsed is not None
            hso = parsed["hookSpecificOutput"]
            self.assertEqual(hso["hookEventName"], "PreToolUse")
            self.assertEqual(hso["permissionDecision"], "deny")
            self.assertIn("Attic", hso["permissionDecisionReason"])

            # Ultron Write inside tests/adversarial -> allowed
            rc, _, parsed = run_guard(
                {
                    "session_id": "cc-sess-2",
                    "agent_type": "mindspace:ultron",
                    "cwd": str(repo),
                    "hook_event_name": "PreToolUse",
                    "tool_name": "Write",
                    "tool_input": {"file_path": str(repo / "tests" / "adversarial" / "test_edge.py")},
                }
            )
            self.assertEqual(rc, 0)
            self.assertIsNone(parsed)

            # U Bash file deletion -> Claude Code permissionDecision == "ask"
            rc, _, parsed = run_guard(
                {
                    "session_id": "cc-sess-3",
                    "agent_type": "u",
                    "cwd": str(repo),
                    "hook_event_name": "PreToolUse",
                    "tool_name": "Bash",
                    "tool_input": {"command": "rm orphaned.py"},
                }
            )
            self.assertEqual(rc, 0)
            assert parsed is not None
            self.assertEqual(parsed["hookSpecificOutput"]["permissionDecision"], "ask")

            # E.D.I.T.H. on main -> denied via agent_type
            rc, _, parsed = run_guard(
                {
                    "session_id": "cc-sess-4",
                    "agent_type": "mindspace:edith",
                    "cwd": str(repo),
                    "hook_event_name": "PreToolUse",
                    "tool_name": "Write",
                    "tool_input": {"file_path": str(repo / "poc.py")},
                }
            )
            self.assertEqual(rc, 0)
            assert parsed is not None
            self.assertEqual(parsed["hookSpecificOutput"]["permissionDecision"], "deny")
            self.assertIn("main", parsed["hookSpecificOutput"]["permissionDecisionReason"])


if __name__ == "__main__":
    unittest.main()
