---
name: mindspace
description: >-
  Orchestrate the full 4-phase Project MINDSPACE workflow (F.R.I.D.A.Y.,
  E.D.I.T.H., D.U.M.-E, U, Ultron, J.A.R.V.I.S.) or route to standalone
  persona commands (/spec, /prototype, /cleanup, /audit, /review). Use when
  building, hardening, or reviewing a feature end-to-end with separated
  cognitive roles.
---

# Project MINDSPACE — 4-Phase Orchestrator

Coordinate the six Mindspace subagents across four structured phases with deterministic hook enforcement.

## Standalone Persona Router

When the user only needs a single phase or persona, use the focused command instead of the full pipeline:

| Command | Active Personas | Purpose |
| :--- | :--- | :--- |
| `/spec` | **F.R.I.D.A.Y.** | Translate ambiguous requirements into a pragmatic technical spec |
| `/prototype` | **E.D.I.T.H.** (+ F.R.I.D.A.Y.) | Explore 2–3 isolated `sandbox/*` or `spike/*` PoCs |
| `/cleanup` | **D.U.M.-E** + **U** | Format, lint, scaffold boilerplate, prune dead code, sync docs & fixtures |
| `/audit` | **Ultron** | Adversarial tests (`tests/adversarial/`) & tech-debt audit (`docs/audits/`) |
| `/review` | **J.A.R.V.I.S.** + **F.R.I.D.A.Y.** | Parallel security/type/architecture + pragmatic spec-alignment merge gate |

## Execution Modes

Choose the mode matching the user's request:

- **Interactive Phased Mode (Default):** Run Phases 1–4 via `invoke_subagent`, pausing briefly after Phase 1 (spec sign-off) and Phase 3 (Ultron exploit triage) so the user approves direction before merging or deleting files.
- **Automated Pipeline Mode (`--auto` or batch request):** Execute the bundled `run_workflow` script [scripts/orchestrate.py](./scripts/orchestrate.py) with `Args={"goal": "<user goal>", "skip_prototypes": false}` to run all four phases programmatically with typed JSON handoffs.

Read [references/handoff-schemas.md](./references/handoff-schemas.md) when you need the exact handoff templates between phases.

## Interactive 4-Phase Procedure

Always begin every subagent `Prompt` with its exact `[MINDSPACE:<PERSONA>]` tag on line 1 so lifecycle hooks enforce that persona's guardrails.

### Phase 1: Ideation & Spec (**F.R.I.D.A.Y.** + **E.D.I.T.H.**)
1. Invoke `friday` (`TypeName: "friday"`, `Workspace: "inherit"`) with `[MINDSPACE:FRIDAY]` to extract user constraints, non-goals, and acceptance criteria.
2. Invoke `edith` (`TypeName: "edith"`, `Workspace: "branch"`) with `[MINDSPACE:EDITH]` and F.R.I.D.A.Y.'s constraints to build 2–3 distinct PoCs on a `sandbox/<slug>` or `spike/<slug>` branch.
3. Re-engage `friday` (`send_message` to the existing `friday` subagent) with E.D.I.T.H.'s comparison to trim scope into one concrete implementation spec.
4. **Checkpoint:** Present the trimmed spec to the user for quick approval before modifying production code (skip checkpoint if the user explicitly requested autonomous end-to-end execution).

### Phase 2: Implementation (**D.U.M.-E** + **U**)
1. Invoke `dum-e` (`TypeName: "dum-e"`, `Workspace: "inherit"`) with `[MINDSPACE:DUM-E]` and the approved spec to scaffold boilerplate, implement the changes, format/lint, and verify passing checks.
2. Invoke `u` (`TypeName: "u"`, `Workspace: "inherit"`) with `[MINDSPACE:U]` and the changed file list to sync docstrings/README/changelog, prune dead code, and organize test fixtures.
3. If `u` proposes file deletions, hold execution until human or `jarvis` sign-off.

### Phase 3: Stress-Testing (**Ultron** in "The Attic")
1. Invoke `ultron` (`TypeName: "ultron"`, `Workspace: "inherit"`) with `[MINDSPACE:ULTRON]`, the spec, and the diff/changed files to write adversarial tests under `tests/adversarial/` and an audit report under `docs/audits/`.
2. If Ultron uncovers `CRITICAL` or `HIGH` breaking failures, summarize them and dispatch `dum-e` to fix production code (never let Ultron touch production code) before advancing to Phase 4.

### Phase 4: Final Gatekeeping (**J.A.R.V.I.S.** + **F.R.I.D.A.Y.**)
1. Invoke `jarvis` (`TypeName: "jarvis"`, `Workspace: "inherit"`, prompt starting with `[MINDSPACE:JARVIS]`) and `friday` (`TypeName: "friday"`, `Workspace: "inherit"`, prompt starting with `[MINDSPACE:FRIDAY]`) **in parallel**.
   - `jarvis` audits security, architecture, static types, API compatibility, and executes Ultron's adversarial tests.
   - `friday` audits spec alignment, readability, maintainability, and over-engineering.
2. Synthesize both verdicts into a single **MINDSPACE Final Merge Gate** summary (`APPROVE` only when J.A.R.V.I.S. is `APPROVE` and F.R.I.D.A.Y. is `ALIGNED`).
