# Project MINDSPACE — Antigravity & Claude Code Plugin

<p align="center">
  <img src="assets/logo.svg" alt="Project MINDSPACE Logo" width="128" height="128" />
</p>

A dual-compatible **Google Antigravity** and **Claude Code** plugin implementing the **Project MINDSPACE** six-persona multi-agent coding architecture (_VisionQuest_): **J.A.R.V.I.S.**, **F.R.I.D.A.Y.**, **E.D.I.T.H.**, **D.U.M.-E**, **U**, and **Ultron**.

Each persona isolates a distinct engineering concern with three layers of enforcement:

1. **Native tool allowlists** in `agents/*.md` (Antigravity + Claude Code tool names)
2. **Deterministic cross-platform lifecycle hooks** (`hooks.json` for Antigravity, `.claude-plugin/hooks.json` for Claude Code -> shared Python 3 stdlib scripts)
3. **Structured handoffs & completion criteria** across `skills/`, `agents/`, and `rules/AGENTS.md`

---

## Quick Start

### Install locally in Antigravity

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

### Run locally in Claude Code

Load the shared plugin directory directly without publishing to a marketplace:

```bash
claude plugin validate .
claude --plugin-dir /path/to/mindspace-plugin
```

Inside a Claude Code session, run `/reload-plugins` whenever you edit manifests, hooks, agents, or skills. Shared skills appear as `/mindspace:mindspace`, `/mindspace:spec`, `/mindspace:prototype`, `/mindspace:cleanup`, `/mindspace:audit`, and `/mindspace:review`.

### Slash Commands

| Antigravity  | Claude Code             | Active Personas                     | Use For                                                                                                      |
| :----------- | :---------------------- | :---------------------------------- | :----------------------------------------------------------------------------------------------------------- |
| `/mindspace` | `/mindspace:mindspace`  | All 6 (Phases 1–4)                  | Full lifecycle orchestration (interactive phased checkpoints on both; `--auto` via `run_workflow` on AGY)    |
| `/spec`      | `/mindspace:spec`       | **F.R.I.D.A.Y.**                    | Translate ambiguous requirements into a minimal, pragmatic technical spec                                    |
| `/prototype` | `/mindspace:prototype`  | **E.D.I.T.H.** (+ F.R.I.D.A.Y.)     | Explore 2–3 distinct PoCs on an isolated `sandbox/*` or `spike/*` branch                                     |
| `/cleanup`   | `/mindspace:cleanup`    | **D.U.M.-E** + **U**                | Deterministic formatting, linting, boilerplate, dead-code pruning, doc & fixture sync                        |
| `/audit`     | `/mindspace:audit`      | **Ultron**                          | Adversarial tests (`tests/adversarial/`) & tech-debt audit (`docs/audits/`) in "The Attic"                   |
| `/review`    | `/mindspace:review`     | **J.A.R.V.I.S.** + **F.R.I.D.A.Y.** | Parallel security/type/architecture + pragmatic spec-alignment merge gate                                    |

---

## Persona & Guardrail Matrix

| Persona          | Agent (`agents/`) | Tool Scope (Antigravity / Claude Code)                                                           | Deterministic Hook Guardrails (`hooks.json` & `.claude-plugin/hooks.json`)                                                                          |
| :--------------- | :---------------- | :----------------------------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------------------------------------------------------------------- |
| **J.A.R.V.I.S.** | `jarvis`          | `read_file`, `run_command`, `manage_task` / `Read`, `Grep`, `Glob`, `Bash`                       | Read-only repo; blocks file writes & mutating commands; requires `force_ask`/`ask` on PR label/status writes                                        |
| **F.R.I.D.A.Y.** | `friday`          | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task` / `Read`, `Grep`, `Glob`, `Write`, `Edit`, `Bash` | Writes restricted to `docs/`, `specs/`, `*.md`, or artifacts; requires `force_ask`/`ask` on PR/issue comments                                       |
| **E.D.I.T.H.**   | `edith`           | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`, `search_web` / `Read`, `Grep`, `Glob`, `Write`, `Edit`, `Bash`, `WebSearch` | Isolated `branch` workspace / `worktree`; blocks writes/commits on `main`, `master`, `staging`, `release/*`; requires `sandbox/*` or `spike/*`      |
| **D.U.M.-E**     | `dum-e`           | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task` / `Read`, `Grep`, `Glob`, `Write`, `Edit`, `Bash` | `PostToolUse` verifies every edited file via auto-detected linter/syntax checker; `Stop`/`SubagentStop` blocks completion until checks pass         |
| **U**            | `u`               | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task` / `Read`, `Grep`, `Glob`, `Write`, `Edit`, `Bash` | Intercepts all file deletion commands (`rm`, `git rm`, `Remove-Item`, `del`, etc.) with `force_ask`/`ask` sign-off                                  |
| **Ultron**       | `ultron`          | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task` / `Read`, `Grep`, `Glob`, `Write`, `Edit`, `Bash` | **"The Attic"**: hard-denies writes outside `tests/adversarial/`, `docs/audits/`, `audits/`, or artifacts; blocks git/shell file mutations          |

> **Zero interference with normal sessions:** Persona hooks activate only when a conversation is tagged with `[MINDSPACE:<PERSONA>]` (handled automatically by the skills, orchestrator, and `rules/AGENTS.md`) or when Claude Code dispatches a MINDSPACE subagent (`agent_type`). Regular coding sessions pass through untouched.

---

## Dual-Platform Plugin Layout

Project MINDSPACE uses a sidecar manifest layout so **Antigravity** and **Claude Code** share the same `agents/`, `skills/`, and Python hook engine:

```text
mindspace-plugin/
├── plugin.json                  # Antigravity manifest
├── hooks.json                   # Antigravity lifecycle hooks
├── .claude-plugin/
│   ├── plugin.json              # Claude Code manifest
│   └── hooks.json               # Claude Code lifecycle hooks (${CLAUDE_PLUGIN_ROOT})
├── agents/                      # Shared persona definitions (both runtimes' tool allowlists)
├── skills/                      # Shared Agent Skills (/mindspace, /spec, /prototype, /cleanup, /audit, /review)
├── hooks/                       # Dual-runtime stdlib Python hook scripts (Antigravity + Claude Code JSON protocols)
├── rules/AGENTS.md              # Antigravity coordination rules
└── tests/                       # Unit & subprocess integration tests for both runtimes
```

| Layer | Google Antigravity | Claude Code |
| :--- | :--- | :--- |
| **Manifest** | `plugin.json` | `.claude-plugin/plugin.json` |
| **Hook Registration** | `hooks.json` (`PreToolUse`, `PostToolUse`, `Stop`) | `.claude-plugin/hooks.json` (`PreToolUse`, `PostToolUse`, `Stop`, `SubagentStop`) |
| **Persona Detection** | `[MINDSPACE:<PERSONA>]` in `transcriptPath` / `lastUserInput` | `agent_type` (`mindspace:<agent>` / `<agent>`) + `[MINDSPACE:<PERSONA>]` in `transcript_path` |
| **Subagent Dispatch** | `invoke_subagent` (`TypeName`, `Workspace: "branch"`) + `run_workflow` (`--auto`) | `Agent` tool (`subagent_type: "mindspace:<agent>"`, `isolation: "worktree"`) |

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
# Run unit & hook integration tests (Antigravity + Claude Code)
python3 -m unittest discover -s tests -v

# Validate Antigravity plugin manifest, agents, skills, rules, and hooks
agy plugin validate . --strict

# Validate Claude Code plugin manifest, agents, skills, and hooks
claude plugin validate .
```
