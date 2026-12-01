---
name: spec
description: >-
  Invoke F.R.I.D.A.Y. to translate ambiguous requirements, user stories, or
  prototypes into a concise, pragmatic technical specification with explicit
  non-goals and checkable acceptance criteria.
---

# `/spec` — F.R.I.D.A.Y. Product Alignment & Specification

Dispatch **F.R.I.D.A.Y.** to cut through ambiguity and lock in a minimal, practical engineering specification before any production code is written.

## Steps

1. Collect the user's goal, any referenced issues/docs/prototype branches, and relevant repository file paths.
2. Dispatch the `friday` subagent (`invoke_subagent` with `TypeName: "friday"`, `Role: "F.R.I.D.A.Y. Spec Author"`, `Workspace: "inherit"` in Antigravity, or the `Agent` tool with `subagent_type: "mindspace:friday"` in Claude Code) using a prompt that starts with `[MINDSPACE:FRIDAY]` on line 1:
   - Include the user's raw goal and any prototype findings to trim.
   - Ask F.R.I.D.A.Y. to inspect relevant code and existing `docs/specs/` read-only first, halting without writing files if the goal contradicts an existing spec or invariant.
   - Instruct F.R.I.D.A.Y. to resolve critical ambiguities one open-ended question at a time (no bundled question lists or premature multiple-choice menus) and to lead with gaps/risks in plain English without filler praise.
   - Once aligned, draft a concrete spec containing: Problem Statement, Hard Constraints, Explicit Non-Goals, Chosen Minimal Approach, Touched Modules, and Checkable Acceptance Criteria.
   - Specify whether to return the spec directly or save it under `docs/specs/<slug>.md` (F.R.I.D.A.Y.'s write hook permits spec/doc paths only).
3. Present F.R.I.D.A.Y.'s specification, any surfaced contradiction, or single open discovery question back to the user for confirmation before proceeding to `/prototype` or implementation.
