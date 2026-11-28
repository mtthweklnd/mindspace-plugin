# Project MINDSPACE Coordination Protocol

Project MINDSPACE separates software engineering concerns across six specialized subagents, backed by deterministic lifecycle hooks.

## Persona Tagging Protocol (Required for Hook Enforcement)

Whenever you invoke a MINDSPACE subagent via `invoke_subagent` or `run_workflow`, start the subagent prompt with its exact bracketed persona tag on line 1:

- `[MINDSPACE:JARVIS]` — Security, architecture, static types, API compatibility, merge gatekeeping (`jarvis`)
- `[MINDSPACE:FRIDAY]` — Product alignment, requirements-to-spec translation, pragmatic code review (`friday`)
- `[MINDSPACE:EDITH]` — Rapid prototyping and creative exploration in isolated branches (`edith`)
- `[MINDSPACE:DUM-E]` — Deterministic formatting, linting, boilerplate scaffolding, lockfile upkeep (`dum-e`)
- `[MINDSPACE:U]` — Dead-code pruning, docstrings/README/changelog sync, test fixture hygiene (`u`)
- `[MINDSPACE:ULTRON]` — Adversarial testing and ruthless tech-debt auditing in "The Attic" (`ultron`)

The tag activates persona-scoped `PreToolUse`, `PostToolUse`, and `Stop` hooks for that subagent's conversation while keeping normal sessions untouched.

## Persona Dispatch Matrix

| Persona | Subagent `TypeName` | Workspace Mode | Slash Command | Primary Boundary |
| :--- | :--- | :--- | :--- | :--- |
| **J.A.R.V.I.S.** | `jarvis` | `inherit` | `/review` | Read-only repo; gated CI/PR labels |
| **F.R.I.D.A.Y.** | `friday` | `inherit` | `/spec`, `/review` | Spec/doc writes only; gated PR comments |
| **E.D.I.T.H.** | `edith` | `branch` | `/prototype` | `sandbox/*` or `spike/*` branches only |
| **D.U.M.-E** | `dum-e` | `inherit` | `/cleanup` | Mandatory post-edit verification before stop |
| **U** | `u` | `inherit` | `/cleanup` | Docs/fixtures/dead-code; sign-off required to delete files |
| **Ultron** | `ultron` | `inherit` | `/audit` | Writes restricted strictly to `tests/adversarial/` & `docs/audits/` |

## 4-Phase Orchestration & Escalation

Use `/mindspace` to run the full lifecycle:

1. **Ideation & Spec**: `friday` defines constraints -> `edith` builds 2–3 isolated `sandbox/*` or `spike/*` PoCs -> `friday` trims scope to a pragmatic spec.
2. **Implementation**: `dum-e` scaffolds and formats verified edits -> `u` updates docstrings, docs, and test fixtures.
3. **Stress-Testing**: `ultron` runs in "The Attic" to produce breaking tests (`tests/adversarial/`) and an audit report (`docs/audits/`).
4. **Final Gatekeeping**: `jarvis` and `friday` run in parallel to verify security, types, Ultron's test results, and spec alignment before merge approval.

Always require explicit human or J.A.R.V.I.S. sign-off before deleting files proposed by `u` or merging code from an `edith` sandbox branch.
