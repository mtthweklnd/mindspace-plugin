---
name: audit
description: >-
  Run Ultron in a read-only production sandbox to write breaking tests
  (tests/adversarial/*) and produce a tech-debt and assumption audit report
  (docs/audits/*) without modifying production code.
---

# `/audit` — Ultron Red-Team & Tech-Debt Audit

Dispatch **Ultron** to stress-test code, expose breaking edge cases, and challenge architectural assumptions while keeping production code read-only.

## Steps

1. Identify the audit scope (changed files from `git diff`, a specific module, or pre-release target) and a concise slug for the audit report.
2. Dispatch the `ultron` subagent (`invoke_subagent` with `TypeName: "ultron"`, `Role: "Ultron Red-Team Auditor"`, `Workspace: "inherit"` in Antigravity, or the `Agent` tool with `subagent_type: "mindspace:ultron"` in Claude Code) using a prompt that starts with `[MINDSPACE:ULTRON]` on line 1:
   - Remind Ultron that production source code is read-only (`PreToolUse` hooks deny any write outside `tests/adversarial/`, `docs/audits/`, `audits/`, or the artifact directory).
   - Direct Ultron to write reproducible breaking tests (boundary values, malformed inputs, concurrency/race conditions, failure modes, security edge cases) under `tests/adversarial/`, execute them against unmodified production code, and save the audit report to `docs/audits/<slug>-audit.md`.
3. Report Ultron's confirmed exploits, test execution results, and challenged assumptions clearly to the user.
4. If the user asks to remediate confirmed exploits, dispatch `dum-e` (or the primary agent) to fix production code—never lift Ultron's write restrictions—and verify fixes with `/review`.
