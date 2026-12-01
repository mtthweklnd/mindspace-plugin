---
name: review
description: >-
  Run Phase 4 Final Gatekeeping with J.A.R.V.I.S. (security, architecture,
  static types, API compatibility, Ultron test verification) and F.R.I.D.A.Y.
  (spec alignment, readability, anti-over-engineering) in parallel for a
  unified merge verdict.
---

# `/review` — J.A.R.V.I.S. + F.R.I.D.A.Y. Final Gatekeeping

Dispatch **J.A.R.V.I.S.** and **F.R.I.D.A.Y.** concurrently to evaluate code readiness from complementary angles: rigorous safety/architecture vs. pragmatic product alignment.

## Steps

1. Gather review scope (current `git diff`, branch diff against `main`, PR number, or specific files) plus any relevant spec or Ultron audit report (`docs/audits/`, `tests/adversarial/`).
2. Dispatch both subagents **in parallel** (`invoke_subagent` in Antigravity, or parallel `Agent` calls in Claude Code):
   - **J.A.R.V.I.S.** (`TypeName: "jarvis"`, `Role: "J.A.R.V.I.S. Security & Architecture Gate"`, `Workspace: "inherit"` / `subagent_type: "mindspace:jarvis"`), prompt starting with `[MINDSPACE:JARVIS]`: audit architecture boundaries, security vulnerabilities, static types, API compatibility, and execute test suites including `tests/adversarial/` if present.
   - **F.R.I.D.A.Y.** (`TypeName: "friday"`, `Role: "F.R.I.D.A.Y. Pragmatic Reviewer"`, `Workspace: "inherit"` / `subagent_type: "mindspace:friday"`), prompt starting with `[MINDSPACE:FRIDAY]`: evaluate spec alignment, user problem fit, readability, maintainability, and over-engineering.
3. Wait for both subagents to report back and synthesize one unified **Merge Gate Verdict**:
   - **`APPROVE`**: J.A.R.V.I.S. = `APPROVE` **and** F.R.I.D.A.Y. = `ALIGNED`.
   - **`CHANGES_REQUESTED`**: No `CRITICAL`/`HIGH` blockers, but simplification or `MEDIUM` improvements are requested.
   - **`BLOCK`**: Any `CRITICAL`/`HIGH` security, type, API, or failing adversarial test finding from J.A.R.V.I.S.
4. Present blocking items first with exact `file:line` citations and concrete remediations.
