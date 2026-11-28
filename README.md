# Project MINDSPACE — Antigravity Plugin

A native **Google Antigravity** plugin implementing the **Project MINDSPACE** six-persona multi-agent coding architecture (*VisionQuest*): **J.A.R.V.I.S.**, **F.R.I.D.A.Y.**, **E.D.I.T.H.**, **D.U.M.-E**, **U**, and **Ultron**.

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
  "entries": [
    { "path": "/path/to/mindspace-plugin" }
  ]
}
```

### Slash Commands

| Command | Active Personas | Use For |
| :--- | :--- | :--- |
| `/mindspace` | All 6 (Phases 1–4) | Full lifecycle orchestration (interactive phased checkpoints or `--auto` via `run_workflow`) |
| `/spec` | **F.R.I.D.A.Y.** | Translate ambiguous requirements into a minimal, pragmatic technical spec |
| `/prototype` | **E.D.I.T.H.** (+ F.R.I.D.A.Y.) | Explore 2–3 distinct PoCs on an isolated `sandbox/*` or `spike/*` branch |
| `/cleanup` | **D.U.M.-E** + **U** | Deterministic formatting, linting, boilerplate, dead-code pruning, doc & fixture sync |
| `/audit` | **Ultron** | Adversarial tests (`tests/adversarial/`) & tech-debt audit (`docs/audits/`) in "The Attic" |
| `/review` | **J.A.R.V.I.S.** + **F.R.I.D.A.Y.** | Parallel security/type/architecture + pragmatic spec-alignment merge gate |

---

## Persona & Guardrail Matrix

| Persona | Agent (`agents/`) | Tool Scope | Deterministic Hook Guardrails (`hooks.json`) |
| :--- | :--- | :--- | :--- |
| **J.A.R.V.I.S.** | `jarvis` | `read_file`, `run_command`, `manage_task` | Read-only repo; blocks file writes & mutating commands; requires `force_ask` on PR label/status writes |
| **F.R.I.D.A.Y.** | `friday` | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task` | Writes restricted to `docs/`, `specs/`, `*.md`, or artifacts; requires `force_ask` on PR/issue comments |
| **E.D.I.T.H.** | `edith` | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task`, `search_web` | Isolated `branch` workspace; blocks writes/commits on `main`, `master`, `staging`, `release/*`; requires `sandbox/*` or `spike/*` |
| **D.U.M.-E** | `dum-e` | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task` | `PostToolUse` verifies every edited file via auto-detected linter/syntax checker; `Stop` blocks completion until checks pass |
| **U** | `u` | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task` | Intercepts all file deletion commands (`rm`, `git rm`, `Remove-Item`, `del`, etc.) with `force_ask` sign-off |
| **Ultron** | `ultron` | `read_file`, `write_file`, `edit_file`, `run_command`, `manage_task` | **"The Attic"**: hard-denies writes outside `tests/adversarial/`, `docs/audits/`, `audits/`, or artifacts; blocks git/shell file mutations |

> **Zero interference with normal sessions:** Persona hooks activate only for conversations tagged with `[MINDSPACE:<PERSONA>]` (handled automatically by the skills, orchestrator, and `rules/AGENTS.md`). Regular coding conversations pass through untouched.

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
