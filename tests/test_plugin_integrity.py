"""Structural integrity tests for the Project MINDSPACE Antigravity plugin."""

from __future__ import annotations

import ast
import json
import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent

ALLOWED_MANIFEST_KEYS = {
    "$schema",
    "name",
    "displayName",
    "version",
    "description",
    "logo",
    "suggestedPrompts",
    "author",
    "homepage",
    "repository",
    "disabled",
    "extensions",
}

EXPECTED_AGENTS = {"jarvis", "friday", "edith", "dum-e", "u", "ultron"}
EXPECTED_SKILLS = {"mindspace", "spec", "prototype", "cleanup", "audit", "review"}


def parse_frontmatter(md_path: Path) -> dict[str, str]:
    text = md_path.read_text(encoding="utf-8")
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not match:
        return {}
    block = match.group(1)
    result: dict[str, str] = {}
    current_key: str | None = None
    for raw_line in block.splitlines():
        if not raw_line.strip():
            continue
        if not raw_line.startswith((" ", "\t", "-")) and ":" in raw_line:
            key, val = raw_line.split(":", 1)
            current_key = key.strip()
            result[current_key] = val.strip()
        elif current_key:
            result[current_key] = (result[current_key] + " " + raw_line.strip()).strip()
    return result


class TestPluginIntegrity(unittest.TestCase):
    def test_plugin_manifest_uses_only_supported_fields(self) -> None:
        manifest_path = PLUGIN_ROOT / "plugin.json"
        self.assertTrue(manifest_path.is_file())
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        unknown = set(manifest.keys()) - ALLOWED_MANIFEST_KEYS
        self.assertEqual(unknown, set(), f"Unsupported plugin.json fields: {unknown}")
        self.assertEqual(manifest["name"], "mindspace")
        self.assertTrue((PLUGIN_ROOT / manifest["logo"]).is_file())
        self.assertLessEqual(len(manifest.get("suggestedPrompts", [])), 3)

    def test_hooks_json_structure_and_scripts_exist(self) -> None:
        hooks_path = PLUGIN_ROOT / "hooks.json"
        self.assertTrue(hooks_path.is_file())
        hooks = json.loads(hooks_path.read_text(encoding="utf-8"))
        self.assertIsInstance(hooks, dict)

        for hook_name, spec in hooks.items():
            for grouped_event in ("PreToolUse", "PostToolUse"):
                if grouped_event in spec:
                    for group in spec[grouped_event]:
                        self.assertIn("matcher", group, f"{hook_name}.{grouped_event} missing matcher")
                        self.assertIn("hooks", group, f"{hook_name}.{grouped_event} missing hooks list")
                        for handler in group["hooks"]:
                            cmd_parts = handler["command"].split()
                            script_rel = next((p for p in cmd_parts if p.endswith(".py")), None)
                            self.assertIsNotNone(script_rel)
                            self.assertTrue((PLUGIN_ROOT / script_rel).is_file(), f"Missing hook script: {script_rel}")
            if "Stop" in spec:
                for handler in spec["Stop"]:
                    self.assertIn("command", handler)
                    cmd_parts = handler["command"].split()
                    script_rel = next((p for p in cmd_parts if p.endswith(".py")), None)
                    self.assertIsNotNone(script_rel)
                    self.assertTrue((PLUGIN_ROOT / script_rel).is_file(), f"Missing stop script: {script_rel}")

    def test_all_six_agents_exist_with_valid_frontmatter(self) -> None:
        agents_dir = PLUGIN_ROOT / "agents"
        found = {p.stem for p in agents_dir.glob("*.md")}
        self.assertEqual(found, EXPECTED_AGENTS)

        for name in EXPECTED_AGENTS:
            agent_file = agents_dir / f"{name}.md"
            fm = parse_frontmatter(agent_file)
            self.assertEqual(fm.get("name"), name)
            self.assertTrue(fm.get("description"), f"{name}.md missing description")
            self.assertEqual(fm.get("subagent"), "true")
            self.assertIn("tools", fm, f"{name}.md must declare explicit tools allowlist")
            self.assertNotIn("model", fm, f"{name}.md should not include unsupported 'model' field")
            self.assertNotIn("color", fm, f"{name}.md should not include unsupported 'color' field")

        # Verify J.A.R.V.I.S. has no write/edit tools in its allowlist (Antigravity or Claude Code)
        jarvis_fm = parse_frontmatter(agents_dir / "jarvis.md")
        self.assertNotIn("write_file", jarvis_fm["tools"])
        self.assertNotIn("edit_file", jarvis_fm["tools"])
        self.assertNotIn("Write", jarvis_fm["tools"])
        self.assertNotIn("Edit", jarvis_fm["tools"])

    def test_claude_plugin_manifest_matches_root_manifest(self) -> None:
        root_manifest = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))
        claude_manifest_path = PLUGIN_ROOT / ".claude-plugin" / "plugin.json"
        self.assertTrue(claude_manifest_path.is_file(), "Missing .claude-plugin/plugin.json")
        claude_manifest = json.loads(claude_manifest_path.read_text(encoding="utf-8"))
        for key in ("name", "version", "description"):
            self.assertEqual(
                claude_manifest.get(key),
                root_manifest.get(key),
                f".claude-plugin/plugin.json '{key}' must match root plugin.json",
            )

    def test_claude_hooks_json_structure_and_scripts_exist(self) -> None:
        claude_manifest = json.loads(
            (PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
        )
        hooks_rel = claude_manifest.get("hooks", "./hooks/hooks.json")
        self.assertIsInstance(hooks_rel, str)
        claude_hooks_path = (PLUGIN_ROOT / hooks_rel).resolve()
        self.assertTrue(claude_hooks_path.is_file(), f"Missing Claude Code hooks file: {hooks_rel}")
        data = json.loads(claude_hooks_path.read_text(encoding="utf-8"))
        self.assertIsInstance(data.get("hooks"), dict)
        hooks = data["hooks"]

        for event in ("PreToolUse", "PostToolUse", "Stop", "SubagentStop"):
            self.assertIn(event, hooks, f"{hooks_rel} missing {event}")
            self.assertTrue(hooks[event], f"{hooks_rel} {event} must be non-empty")
            for group in hooks[event]:
                self.assertIn("hooks", group, f"{hooks_rel} {event} group missing hooks list")
                for handler in group["hooks"]:
                    cmd = handler["command"]
                    self.assertIn("${CLAUDE_PLUGIN_ROOT}", cmd)
                    match = re.search(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\s\"']+\.py)", cmd)
                    self.assertIsNotNone(match, f"Could not parse script path from: {cmd}")
                    assert match is not None
                    self.assertTrue(
                        (PLUGIN_ROOT / match.group(1)).is_file(),
                        f"Missing Claude Code hook script: {match.group(1)}",
                    )

    def test_all_six_skills_exist_and_names_match_folders(self) -> None:
        skills_dir = PLUGIN_ROOT / "skills"
        found = {p.name for p in skills_dir.iterdir() if p.is_dir()}
        self.assertEqual(found, EXPECTED_SKILLS)

        for skill_name in EXPECTED_SKILLS:
            skill_md = skills_dir / skill_name / "SKILL.md"
            self.assertTrue(skill_md.is_file(), f"Missing {skill_md}")
            fm = parse_frontmatter(skill_md)
            self.assertEqual(fm.get("name"), skill_name)
            self.assertTrue(fm.get("description"), f"{skill_name} SKILL.md missing description")

    def test_rules_under_size_budget_and_no_frontmatter(self) -> None:
        rules_file = PLUGIN_ROOT / "rules" / "AGENTS.md"
        self.assertTrue(rules_file.is_file())
        content = rules_file.read_text(encoding="utf-8")
        self.assertLess(len(content.encode("utf-8")), 24_000)
        self.assertFalse(content.startswith("---"), "rules/AGENTS.md should be plain markdown without frontmatter")

    def test_orchestrate_workflow_script_compiles_with_top_level_await(self) -> None:
        script_path = PLUGIN_ROOT / "skills" / "mindspace" / "scripts" / "orchestrate.py"
        self.assertTrue(script_path.is_file())
        source = script_path.read_text(encoding="utf-8")
        compile(source, str(script_path), "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)


if __name__ == "__main__":
    unittest.main()
