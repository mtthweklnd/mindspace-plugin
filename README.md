# Project MINDSPACE — Antigravity Plugin

A native **Google Antigravity** plugin implementing the **Project MINDSPACE** six-persona multi-agent coding architecture (_VisionQuest_): **J.A.R.V.I.S.**, **F.R.I.D.A.Y.**, **E.D.I.T.H.**, **D.U.M.-E**, **U**, and **Ultron**.

Each persona isolates a distinct engineering concern with three layers of enforcement:

1. **Native tool allowlists** in `agents/*.md`
2. **Deterministic cross-platform lifecycle hooks** (`hooks.json` -> Python 3 stdlib scripts)
3. **Structured handoffs & completion criteria** across `skills/`, `agents/`, and `rules/AGENTS.md`

---

## Quick Start

### Install locally

```bash
agy plugin validate . --strict
agy plugin install .
```

Or register directly in a workspace via `.agents/plugins.json`:

```json
{
  "entries": [{ "path": "/path/to/mindspace-plugin" }]
}
```

### Slash Commands

| Command      | Active Personas                     | Use For                                                                                      |
| :----------- | :---------------------------------- | :------------------------------------------------------------------------------------------- |
| `/mindspace` | All 6 (Phases 1–4)                  | Full lifecycle orchestration (interactive phased checkpoints or `--auto` via `run_workflow`) |
| `/spec`      | **F.R.I.D.A.Y.**                    | Translate ambiguous requirements into a minimal, pragmatic technical spec                    |
| `/prototype` | **E.D.I.T.H.** (+ F.R.I.D.A.Y.)     | Explore 2–3 distinct PoCs on an isolated `sandbox/*` or `spike/*` branch                     |
| `/cleanup`   | **D.U.M.-E** + **U**                | Deterministic formatting, linting, boilerplate, dead-code pruning, doc & fixture sync        |
| `/audit`     | **Ultron**                          | Adversarial tests (`tests/adversarial/`) & tech-debt audit (`docs/audits/`) in "The Attic"   |
| `/review`    | **J.A.R.V.I.S.** + **F.R.I.D.A.Y.** | Parallel security/type/architecture + pragmatic spec-alignment merge gate                    |

---

## Persona & Guardrail Matrix

| Persona          | Agent (`agents/`) | Tool Scope                                                                         | Deterministic Hook Guardrails (`hooks.json`)                                                                                               |
| :--------------- | :---------------- | :--------------------------------------------------------------------------------- | :----------------------------------------------------------------------------------------------------------------------------------------- |
| **J.A.R.V.I.S.** | `jarvis`          | `read_file`, `run_command`, `manage_task`                                          | Read-only repo; blocks file writes & mutating commands; requires `force_ask` on PR label/status writes                                     |
| **F.R.I.D.A.Y.** | `friday`          | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`               | Writes restricted to `docs/`, `specs/`, `*.md`, or artifacts; requires `force_ask` on PR/issue comments                                    |
| **E.D.I.T.H.**   | `edith`           | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`, `search_web` | Isolated `branch` workspace; blocks writes/commits on `main`, `master`, `staging`, `release/*`; requires `sandbox/*` or `spike/*`          |
| **D.U.M.-E**     | `dum-e`           | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`               | `PostToolUse` verifies every edited file via auto-detected linter/syntax checker; `Stop` blocks completion until checks pass               |
| **U**            | `u`               | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`               | Intercepts all file deletion commands (`rm`, `git rm`, `Remove-Item`, `del`, etc.) with `force_ask` sign-off                               |
| **Ultron**       | `ultron`          | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`               | **"The Attic"**: hard-denies writes outside `tests/adversarial/`, `docs/audits/`, `audits/`, or artifacts; blocks git/shell file mutations |

> **Zero interference with normal sessions:** Persona hooks activate only for conversations tagged with `[MINDSPACE:<PERSONA>]` (handled automatically by the skills, orchestrator, and `rules/AGENTS.md`). Regular coding conversations pass through untouched.

---

## Agent Handoff & Communication Workflow

All personas are dispatched by the Coordinator (interactive `/mindspace` or automated `orchestrate.py`) using structured handoff contracts ([handoff-schemas.md](skills/mindspace/references/handoff-schemas.md)) rather than raw conversation transcripts.

```mermaid
---
config:
  theme: redux-color
---
sequenceDiagram
    actor User
    participant Coord as Coordinator
    participant FRIDAY as F.R.I.D.A.Y.
    participant EDITH as E.D.I.T.H.
    participant DUME as D.U.M.-E
    participant U
    participant Ultron
    participant JARVIS as J.A.R.V.I.S.

    User->>Coord: Goal / /mindspace

    Note over Coord,EDITH: Phase 1 — Ideation & Spec
    Coord->>FRIDAY: [MINDSPACE:FRIDAY] Goal + context
    FRIDAY-->>Coord: Constraints, non-goals, acceptance criteria
    opt Prototype exploration enabled
        Coord->>EDITH: [MINDSPACE:EDITH] Constraints (isolated spike/* branch)
        EDITH-->>Coord: 2-3 smoke-tested PoCs + trade-off table
    end
    Coord->>FRIDAY: Trim scope to final spec (docs/specs/<slug>.md)
    FRIDAY-->>Coord: SpecHandoff
    Coord-->>User: Checkpoint: Spec sign-off

    Note over Coord,U: Phase 2 — Implementation & Hygiene
    Coord->>DUME: [MINDSPACE:DUM-E] SpecHandoff
    DUME-->>Coord: Verified code edits (PostToolUse + Stop gates pass)
    Coord->>U: [MINDSPACE:U] Changed file list
    U-->>Coord: ImplementationSummary + Proposed Deletions (held for sign-off)

    Note over Coord,Ultron: Phase 3 — Adversarial Stress-Testing
    Coord->>Ultron: [MINDSPACE:ULTRON] Spec + ImplementationSummary
    Ultron-->>Coord: UltronAuditReport (tests/adversarial/, docs/audits/)
    opt CRITICAL or HIGH exploits confirmed
        Coord->>DUME: [MINDSPACE:DUM-E] Patch production code for failing exploits
        DUME-->>Coord: Verified remediation edits
    end

    Note over Coord,JARVIS: Phase 4 — Parallel Final Gatekeeping
    par Security, Types, API & Attic Tests
        Coord->>JARVIS: [MINDSPACE:JARVIS] Diff + UltronAuditReport + U deletions
        JARVIS-->>Coord: Gatekeeper Verdict (APPROVE / CHANGES_REQUESTED / BLOCK)
    and Pragmatic Spec Alignment
        Coord->>FRIDAY: [MINDSPACE:FRIDAY] Diff + SpecHandoff + UltronAuditReport
        FRIDAY-->>Coord: Alignment Verdict (ALIGNED / NEEDS_SIMPLIFICATION / MISALIGNED)
    end

    Coord-->>User: Unified Final Merge Gate (APPROVE requires JARVIS + FRIDAY)
```

---

## Optional Repository Configuration (`.mindspace.json`)

Project MINDSPACE auto-detects Python, JavaScript/TypeScript, Rust, Go, R, Shell, and JSON toolchains out of the box. Any target repository can customize behavior by adding an optional `.mindspace.json` at its root:

```json
{
  "protectedBranches": ["main", "master", "staging", "production"],
  "protectedBranchPrefixes": ["release/"],
  "sandboxBranchPrefixes": ["sandbox/", "spike/"],
  "atticPaths": ["tests/adversarial/", "docs/audits/", "audits/"],
  "specPaths": ["docs/", "specs/", "*.md"],
  "verifyCommands": {
    ".py": "ruff check {file}"
  },
  "globalEnforcement": false
}
```

Inspect what MINDSPACE detects in any repository:

```bash
python3 hooks/detect_toolchain.py /path/to/repo
```

---

## Development & Verification

Requires **Python 3.8+** (`python3` on `PATH`) and no third-party packages.

```bash
# Run unit & hook integration tests
python3 -m unittest discover -s tests -v

# Validate Antigravity plugin manifest, agents, skills, rules, and hooks
agy plugin validate . --strict
```
