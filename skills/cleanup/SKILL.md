---
name: cleanup
description: >-
  Invoke D.U.M.-E and U to format and lint modified code, scaffold boilerplate,
  prune dead code, sync docstrings/READMEs/changelogs, and organize test
  fixtures with mandatory verification and deletion sign-off.
---

# `/cleanup` — D.U.M.-E + U Maintenance & Hygiene

Dispatch the Stark workshop duo (**D.U.M.-E** and **U**) to execute deterministic formatting, linting, boilerplate upkeep, documentation synchronization, and dead-code cleanup.

## Steps

1. Identify target files or recent changes (`git status` / `git diff` scope, or paths named by the user).
2. **D.U.M.-E Pass (Formatting, Linting & Boilerplate)**:
   - Dispatch `dum-e` (`invoke_subagent` with `TypeName: "dum-e"`, `Role: "D.U.M.-E Formatter & Linter"`, `Workspace: "inherit"` in Antigravity, or the `Agent` tool with `subagent_type: "mindspace:dum-e"` in Claude Code) starting the prompt with `[MINDSPACE:DUM-E]`.
   - Have D.U.M.-E auto-detect the project's formatter/linter/typechecker, apply safe deterministic fixes (or requested boilerplate scaffolding), and verify all edited files pass (`PostToolUse` and `Stop`/`SubagentStop` hooks enforce passing checks).
3. **U Pass (Hygiene, Docs & Dead-Code Cleanup)**:
   - Dispatch `u` (`invoke_subagent` with `TypeName: "u"`, `Role: "U Hygiene & Docs"`, `Workspace: "inherit"` in Antigravity, or the `Agent` tool with `subagent_type: "mindspace:u"` in Claude Code) starting the prompt with `[MINDSPACE:U]`.
   - Have U prune provably unused symbols, synchronize inline docstrings, `README.md`, and `CHANGELOG.md` with current behavior, organize test fixtures, and verify tests still pass.
   - Instruct U to list any orphaned files in a **Deletion Manifest** without deleting them directly (deletion commands trigger mandatory `force_ask` confirmation).
4. Present D.U.M.-E's status report, U's hygiene checklist, and—if orphaned files were found—ask for human or J.A.R.V.I.S. sign-off before deleting any file.
