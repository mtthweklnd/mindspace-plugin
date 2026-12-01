"""Unit tests for MINDSPACE persona detection and non-interference guarantees."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT / "hooks"))

from mindspace_lib import detect_persona


class TestPersonaDetection(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_env = os.environ.pop("MINDSPACE_PERSONA", None)

    def tearDown(self) -> None:
        if self._orig_env is not None:
            os.environ["MINDSPACE_PERSONA"] = self._orig_env
        else:
            os.environ.pop("MINDSPACE_PERSONA", None)

    def test_detects_all_six_personas_from_last_user_input(self) -> None:
        cases = {
            "[MINDSPACE:JARVIS]\nReview PR": "JARVIS",
            "  [mindspace:friday] Draft spec": "FRIDAY",
            "[MINDSPACE:EDITH]\nExplore PoCs": "EDITH",
            "[MINDSPACE:DUM-E]\nFormat code": "DUM-E",
            "[MINDSPACE:U]\nSync docs": "U",
            "[MINDSPACE:ULTRON]\nBreak everything": "ULTRON",
        }
        for prompt, expected in cases.items():
            with self.subTest(expected=expected):
                self.assertEqual(detect_persona({"lastUserInput": prompt}), expected)

    def test_ignores_casual_mid_sentence_tag_mentions(self) -> None:
        payload = {"lastUserInput": "Can you explain how [MINDSPACE:ULTRON] works?"}
        self.assertIsNone(detect_persona(payload))

    def test_detects_persona_from_first_transcript_user_step_across_turns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            transcript = Path(tmp) / "transcript.jsonl"
            steps = [
                {"step_index": 0, "type": "USER_INPUT", "content": "[MINDSPACE:ULTRON]\nAudit auth.py"},
                {"step_index": 1, "type": "PLANNER_RESPONSE", "content": "Inspecting..."},
                {"step_index": 2, "type": "USER_INPUT", "content": "Follow-up without tag"},
            ]
            transcript.write_text("\n".join(json.dumps(s) for s in steps), encoding="utf-8")

            payload = {
                "transcriptPath": str(transcript),
                "lastUserInput": "Follow-up without tag",
            }
            self.assertEqual(detect_persona(payload), "ULTRON")

    def test_normal_conversation_transcript_returns_none_even_if_later_step_mentions_tag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            transcript = Path(tmp) / "transcript.jsonl"
            steps = [
                {"step_index": 0, "type": "USER_INPUT", "content": "Fix a typo in README.md"},
                {"step_index": 1, "type": "USER_INPUT", "content": "[MINDSPACE:ULTRON] mentioned later"},
            ]
            transcript.write_text("\n".join(json.dumps(s) for s in steps), encoding="utf-8")

            payload = {
                "transcriptPath": str(transcript),
                "lastUserInput": "Fix a typo in README.md",
            }
            self.assertIsNone(detect_persona(payload))

    def test_handles_corrupt_or_missing_transcript_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            corrupt = Path(tmp) / "bad.jsonl"
            corrupt.write_text("{not valid json\n", encoding="utf-8")
            self.assertIsNone(detect_persona({"transcriptPath": str(corrupt)}))
            self.assertIsNone(detect_persona({"transcriptPath": str(Path(tmp) / "missing.jsonl")}))

    def test_detects_claude_code_agent_type_bare_and_namespaced(self) -> None:
        cases = {
            "jarvis": "JARVIS",
            "mindspace:friday": "FRIDAY",
            "mindspace:edith": "EDITH",
            "dum-e": "DUM-E",
            "mindspace:u": "U",
            "mindspace:ultron": "ULTRON",
        }
        for agent_type, expected in cases.items():
            with self.subTest(agent_type=agent_type):
                self.assertEqual(detect_persona({"agent_type": agent_type}), expected)
        self.assertIsNone(detect_persona({"agent_type": "general-purpose"}))

    def test_detects_persona_from_claude_code_transcript_jsonl(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # String message content
            transcript_str = Path(tmp) / "cc-str.jsonl"
            steps = [
                {
                    "type": "user",
                    "message": {"role": "user", "content": "[MINDSPACE:FRIDAY]\nDraft spec"},
                },
                {
                    "type": "assistant",
                    "message": {"role": "assistant", "content": "Reviewing..."},
                },
            ]
            transcript_str.write_text("\n".join(json.dumps(s) for s in steps), encoding="utf-8")
            self.assertEqual(detect_persona({"transcript_path": str(transcript_str)}), "FRIDAY")

            # Structured content-block list
            transcript_blocks = Path(tmp) / "cc-blocks.jsonl"
            steps_blocks = [
                {
                    "type": "user",
                    "message": {
                        "role": "user",
                        "content": [{"type": "text", "text": "[MINDSPACE:ULTRON]\nAudit code"}],
                    },
                }
            ]
            transcript_blocks.write_text(
                "\n".join(json.dumps(s) for s in steps_blocks), encoding="utf-8"
            )
            self.assertEqual(detect_persona({"transcript_path": str(transcript_blocks)}), "ULTRON")

            # Normal Claude session ignores later turn mentioning tag
            transcript_normal = Path(tmp) / "cc-normal.jsonl"
            steps_normal = [
                {"type": "user", "message": {"role": "user", "content": "Fix README typo"}},
                {
                    "type": "user",
                    "message": {"role": "user", "content": "[MINDSPACE:ULTRON] mentioned later"},
                },
            ]
            transcript_normal.write_text(
                "\n".join(json.dumps(s) for s in steps_normal), encoding="utf-8"
            )
            self.assertIsNone(detect_persona({"transcript_path": str(transcript_normal)}))


if __name__ == "__main__":
    unittest.main()
