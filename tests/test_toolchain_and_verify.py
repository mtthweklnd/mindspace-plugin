"""Unit & integration tests for toolchain detection and D.U.M.-E verification hooks."""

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
sys.path.insert(0, str(PLUGIN_ROOT / "hooks"))

from detect_toolchain import detect_toolchain, verify_file

POST_HOOK = PLUGIN_ROOT / "hooks" / "post_edit_verify.py"
STOP_HOOK = PLUGIN_ROOT / "hooks" / "stop_verify_gate.py"


def run_hook(script: Path, payload: dict[str, Any], plugin_data: str) -> tuple[int, dict[str, Any]]:
    env = dict(os.environ)
    env.pop("MINDSPACE_PERSONA", None)
    env["PLUGIN_DATA"] = plugin_data
    proc = subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        cwd=str(PLUGIN_ROOT),
        env=env,
        timeout=15,
        check=False,
    )
    return proc.returncode, json.loads(proc.stdout.strip())


class TestToolchainAndVerify(unittest.TestCase):
    def test_detect_toolchain_multi_ecosystem(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
            (repo / "package.json").write_text(json.dumps({"scripts": {"test": "node --test"}}), encoding="utf-8")
            (repo / "Cargo.toml").write_text("[package]\nname='demo'\n", encoding="utf-8")
            (repo / "go.mod").write_text("module example.com/demo\n", encoding="utf-8")
            (repo / "DESCRIPTION").write_text("Package: demo\n", encoding="utf-8")

            info = detect_toolchain(repo)
            self.assertIn("python", info["ecosystems"])
            self.assertIn("javascript/typescript", info["ecosystems"])
            self.assertIn("rust", info["ecosystems"])
            self.assertIn("go", info["ecosystems"])
            self.assertIn("r", info["ecosystems"])

    def test_detect_toolchain_plugin_repo_itself(self) -> None:
        info = detect_toolchain(PLUGIN_ROOT)
        self.assertIn("python", info["ecosystems"])
        self.assertTrue(info["tests"])

    def test_verify_file_catches_invalid_python_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            bad_py = repo / "broken.py"
            bad_py.write_text("def nope(:\n    pass\n", encoding="utf-8")
            res_py = verify_file(bad_py, repo)
            self.assertEqual(res_py["status"], "fail")

            good_py = repo / "good.py"
            good_py.write_text("def ok() -> int:\n    return 1\n", encoding="utf-8")
            res_good_py = verify_file(good_py, repo)
            self.assertEqual(res_good_py["status"], "pass")

            bad_json = repo / "broken.json"
            bad_json.write_text("{invalid", encoding="utf-8")
            res_json = verify_file(bad_json, repo)
            self.assertEqual(res_json["status"], "fail")

            good_json = repo / "ok.json"
            good_json.write_text('{"ok": true}\n', encoding="utf-8")
            self.assertEqual(verify_file(good_json, repo)["status"], "pass")

    def test_dume_post_edit_and_stop_gate_flow_without_infinite_loop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as data_dir:
            repo = Path(tmp)
            target = repo / "module.py"
            target.write_text("def broken(:\n", encoding="utf-8")
            conv_id = "conv-dume-test-01"

            # 1. D.U.M.-E saves broken Python file -> PostToolUse returns {} and records failure
            rc, out = run_hook(
                POST_HOOK,
                {
                    "conversationId": conv_id,
                    "cwd": str(repo),
                    "lastUserInput": "[MINDSPACE:DUM-E]\nScaffold module.py",
                    "toolCall": {"name": "write_file", "args": {"Path": str(target)}},
                },
                data_dir,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(out, {})

            # 2. Stop hook with continuationActive=False -> forces continue with diagnostics
            rc, stop_out = run_hook(
                STOP_HOOK,
                {
                    "conversationId": conv_id,
                    "cwd": str(repo),
                    "lastUserInput": "[MINDSPACE:DUM-E]\nScaffold module.py",
                    "terminationReason": "NO_TOOL_CALL",
                    "continuationActive": False,
                },
                data_dir,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(stop_out["decision"], "continue")
            self.assertIn("module.py", stop_out["reason"])

            # 3. Stop hook with continuationActive=True -> allows stop (prevents infinite loop)
            rc, stop_loop = run_hook(
                STOP_HOOK,
                {
                    "conversationId": conv_id,
                    "cwd": str(repo),
                    "lastUserInput": "[MINDSPACE:DUM-E]\nScaffold module.py",
                    "terminationReason": "NO_TOOL_CALL",
                    "continuationActive": True,
                },
                data_dir,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(stop_loop["decision"], "stop")

            # 4. D.U.M.-E fixes the file -> PostToolUse records pass -> Stop hook allows stop
            target.write_text("def fixed() -> int:\n    return 42\n", encoding="utf-8")
            rc, out = run_hook(
                POST_HOOK,
                {
                    "conversationId": conv_id,
                    "cwd": str(repo),
                    "lastUserInput": "[MINDSPACE:DUM-E]\nScaffold module.py",
                    "toolCall": {"name": "write_file", "args": {"Path": str(target)}},
                },
                data_dir,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(out, {})

            rc, stop_ok = run_hook(
                STOP_HOOK,
                {
                    "conversationId": conv_id,
                    "cwd": str(repo),
                    "lastUserInput": "[MINDSPACE:DUM-E]\nScaffold module.py",
                    "terminationReason": "NO_TOOL_CALL",
                    "continuationActive": False,
                },
                data_dir,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(stop_ok["decision"], "stop")

    def test_custom_mindspace_json_verify_command_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / ".mindspace.json").write_text(
                json.dumps({"verifyCommands": {".txt": f'"{sys.executable}" -c "import sys; sys.exit(1)"'}}),
                encoding="utf-8",
            )
            txt = repo / "sample.txt"
            txt.write_text("hello\n", encoding="utf-8")
            res = verify_file(txt, repo)
            self.assertEqual(res["status"], "fail")

    def test_claude_code_dume_post_edit_and_subagent_stop_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as data_dir:
            repo = Path(tmp)
            target = repo / "module.py"
            target.write_text("def broken(:\n", encoding="utf-8")

            # 1. Claude Code PostToolUse records failure keyed by agent_id
            rc, out = run_hook(
                POST_HOOK,
                {
                    "session_id": "cc-main",
                    "agent_id": "cc-dume-01",
                    "agent_type": "mindspace:dum-e",
                    "cwd": str(repo),
                    "hook_event_name": "PostToolUse",
                    "tool_name": "Write",
                    "tool_input": {"file_path": str(target)},
                },
                data_dir,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(out, {})

            # 2. SubagentStop with stop_hook_active=False -> blocks stop
            rc, stop_out = run_hook(
                STOP_HOOK,
                {
                    "session_id": "cc-main",
                    "agent_id": "cc-dume-01",
                    "agent_type": "mindspace:dum-e",
                    "cwd": str(repo),
                    "hook_event_name": "SubagentStop",
                    "stop_hook_active": False,
                },
                data_dir,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(stop_out["decision"], "block")
            self.assertIn("module.py", stop_out["reason"])

            # 3. SubagentStop with stop_hook_active=True -> allows stop (prevents infinite loop)
            rc, stop_loop = run_hook(
                STOP_HOOK,
                {
                    "session_id": "cc-main",
                    "agent_id": "cc-dume-01",
                    "agent_type": "mindspace:dum-e",
                    "cwd": str(repo),
                    "hook_event_name": "SubagentStop",
                    "stop_hook_active": True,
                },
                data_dir,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(stop_loop, {})

            # 4. Fix file -> PostToolUse records pass -> SubagentStop allows stop ({})
            target.write_text("def fixed() -> int:\n    return 42\n", encoding="utf-8")
            rc, out = run_hook(
                POST_HOOK,
                {
                    "session_id": "cc-main",
                    "agent_id": "cc-dume-01",
                    "agent_type": "mindspace:dum-e",
                    "cwd": str(repo),
                    "hook_event_name": "PostToolUse",
                    "tool_name": "Edit",
                    "tool_input": {"file_path": str(target)},
                },
                data_dir,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(out, {})

            rc, stop_ok = run_hook(
                STOP_HOOK,
                {
                    "session_id": "cc-main",
                    "agent_id": "cc-dume-01",
                    "agent_type": "mindspace:dum-e",
                    "cwd": str(repo),
                    "hook_event_name": "SubagentStop",
                    "stop_hook_active": False,
                },
                data_dir,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(stop_ok, {})


if __name__ == "__main__":
    unittest.main()
