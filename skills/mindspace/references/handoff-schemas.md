# Project MINDSPACE Handoff Contracts

Structured handoff schemas passed between the four orchestration phases so every subagent starts with concise, verifiable context rather than sprawling transcripts.

## Phase 1 -> Phase 2: `SpecHandoff` (F.R.I.D.A.Y. -> D.U.M.-E & U)

- **Problem & Target User**: 1–2 sentences describing the exact user outcome.
- **Hard Constraints**: Security, performance, compatibility, or platform invariants.
- **Explicit Non-Goals**: Scope intentionally excluded from this change.
- **Chosen Approach**: Selected option from E.D.I.T.H.'s PoCs (or direct minimal design) and why alternatives were cut.
- **Touched Modules**: Exact file paths expected to be created or modified.
- **Checkable Acceptance Criteria**: Numbered, observable pass/fail behaviors.

## Phase 2 -> Phase 3: `ImplementationSummary` (D.U.M.-E + U -> Ultron)

- **Files Created / Modified**: Exact list of changed files.
- **Verification Executed**: Formatters, linters, typecheckers, and unit tests run + results.
- **Docs & Fixtures Updated**: Summary of U's hygiene changes.
- **Proposed Deletions**: Any orphaned files awaiting J.A.R.V.I.S. / human sign-off.

## Phase 3 -> Phase 4: `UltronAuditReport` (Ultron -> J.A.R.V.I.S. & F.R.I.D.A.Y.)

- **Adversarial Suite Paths**: Test files added under `tests/adversarial/`.
- **Audit Report Path**: Report written under `docs/audits/`.
- **Confirmed Exploits**: Severity (`CRITICAL`/`HIGH`/`MEDIUM`), reproducing test name, and affected production `file:line`.
- **Challenged Assumptions & Tech Debt**: Concise list of structural weaknesses.

## Phase 4 Output: `GatekeeperVerdict` (J.A.R.V.I.S. + F.R.I.D.A.Y. -> User)

Merge Gate Rule:
- **`APPROVE`**: J.A.R.V.I.S. returns `APPROVE` (zero `CRITICAL`/`HIGH` security, type, API, or adversarial test failures) **AND** F.R.I.D.A.Y. returns `ALIGNED`.
- **`CHANGES_REQUESTED`**: Either persona flags non-critical spec gaps, simplification opportunities, or `MEDIUM` issues.
- **`BLOCK`**: Any `CRITICAL`/`HIGH` security vulnerability, breaking API change, failing static check, or unmitigated Ultron exploit.
