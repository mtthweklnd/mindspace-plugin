---
name: prototype
description: >-
  Invoke E.D.I.T.H. in an isolated sandbox/* or spike/* branch to generate 2-3
  distinct proofs-of-concept, UX variations, or alternative algorithms during
  ideation or stuck architectural loops.
---

# `/prototype` — E.D.I.T.H. Rapid Prototyping

Dispatch **E.D.I.T.H.** in an isolated workspace branch to rapidly build and compare 2–3 distinct, smoke-tested proofs-of-concept without risking `main` or `staging`.

## Steps

1. Clarify the exploration goal and derive a short kebab-case slug (e.g., `spike/<slug>` or `sandbox/<slug>`).
2. Dispatch the `edith` subagent (`invoke_subagent` with `TypeName: "edith"`, `Role: "E.D.I.T.H. Rapid Prototyper"`, `Workspace: "branch"` in Antigravity, or the `Agent` tool with `subagent_type: "mindspace:edith"`, `isolation: "worktree"` in Claude Code) using a prompt that starts with `[MINDSPACE:EDITH]` on line 1:
   - Instruct E.D.I.T.H. to verify/create a `spike/<slug>` or `sandbox/<slug>` branch first (enforced deterministically by `PreToolUse` hooks).
   - Request 2–3 genuinely distinct PoC options (minimal/native, idiomatic/library-assisted, and an optional TRIZ contradiction-resolving Option 3 only when a genuine false compromise exists) with smoke-test output and a trade-off comparison table (pros, risks, secondary operational trade-offs, dependencies, reversibility).
3. Optional scope trim: If the user asks to narrow E.D.I.T.H.'s spikes down to a final buildable plan, dispatch `[MINDSPACE:FRIDAY]` (`TypeName: "friday"`) with E.D.I.T.H.'s comparison table to produce a trimmed spec.
4. Present E.D.I.T.H.'s branch name, spike files, comparison table, and smoke-test evidence to the user. Never merge a prototype branch into `main` or `staging` without explicit user approval.
