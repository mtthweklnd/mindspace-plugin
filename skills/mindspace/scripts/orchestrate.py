"""Automated 4-phase Project MINDSPACE orchestration script for `run_workflow`.

Expected `Args` dict:
    {
        "goal": "Feature or task description (required)",
        "slug": "Optional short kebab-case slug for branches and audit files",
        "skip_prototypes": false,
        "target_paths": []
    }
"""

import json
import re

goal = str(args.get("goal", "")).strip()
if not goal:
    raise ValueError("Missing required workflow arg: 'goal'")

raw_slug = str(args.get("slug", "")).strip()
if not raw_slug:
    raw_slug = re.sub(r"[^a-z0-9]+", "-", goal.lower()).strip("-")[:32] or "mindspace-task"

skip_prototypes = bool(args.get("skip_prototypes", False))
target_paths = args.get("target_paths") or []
paths_hint = f"\nTarget paths: {', '.join(str(p) for p in target_paths)}" if target_paths else ""

# ---------------------------------------------------------------------------
# Phase 1: Ideation & Spec (F.R.I.D.A.Y. + E.D.I.T.H.)
# ---------------------------------------------------------------------------
phase("1. Ideation & Spec")

friday = agent(
    type_name="friday",
    role="F.R.I.D.A.Y. (Product Alignment)",
    workspace="inherit",
)

constraints_schema = {
    "type": "object",
    "properties": {
        "problem": {"type": "string"},
        "constraints": {"type": "array", "items": {"type": "string"}},
        "non_goals": {"type": "array", "items": {"type": "string"}},
        "acceptance_criteria": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["problem", "constraints", "non_goals", "acceptance_criteria"],
}

constraints = await friday(
    f"[MINDSPACE:FRIDAY]\n"
    f"Analyze the following goal and extract concrete constraints, non-goals, "
    f"and checkable acceptance criteria:\n\n{goal}{paths_hint}",
    constraints_schema,
)
log("F.R.I.D.A.Y. defined initial constraints.")

prototype_summary = None
if not skip_prototypes:
    prototype_schema = {
        "type": "object",
        "properties": {
            "branch": {"type": "string"},
            "options": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "summary": {"type": "string"},
                        "pros": {"type": "array", "items": {"type": "string"}},
                        "risks": {"type": "array", "items": {"type": "string"}},
                        "reversibility": {"type": "string"},
                    },
                    "required": ["name", "summary", "pros", "risks"],
                },
            },
            "recommended": {"type": "string"},
        },
        "required": ["branch", "options", "recommended"],
    }

    prototype_summary = await agent(
        f"[MINDSPACE:EDITH]\n"
        f"Create or switch to branch `spike/{raw_slug}` and build 2-3 distinct, "
        f"smoke-tested PoC options satisfying these constraints:\n"
        f"{json.dumps(constraints, indent=2)}\n\nGoal: {goal}{paths_hint}",
        schema=prototype_schema,
        role="E.D.I.T.H. (Rapid Prototyper)",
        type_name="edith",
        workspace="branch",
    )
    log(f"E.D.I.T.H. explored {len(prototype_summary.get('options', []))} prototype(s) on {prototype_summary.get('branch')}.")

spec_schema = {
    "type": "object",
    "properties": {
        "spec_path": {"type": "string"},
        "chosen_approach": {"type": "string"},
        "trimmed_scope": {"type": "array", "items": {"type": "string"}},
        "touched_modules": {"type": "array", "items": {"type": "string"}},
        "acceptance_criteria": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["chosen_approach", "touched_modules", "acceptance_criteria"],
}

proto_context = (
    f"\n\nE.D.I.T.H. Prototypes:\n{json.dumps(prototype_summary, indent=2)}"
    if prototype_summary
    else ""
)

final_spec = await friday(
    f"[MINDSPACE:FRIDAY]\n"
    f"Trim scope to one pragmatic, anti-over-engineering technical specification "
    f"and write it to `docs/specs/{raw_slug}.md`.{proto_context}",
    spec_schema,
)
del friday
log(f"F.R.I.D.A.Y. finalized spec: {final_spec.get('spec_path', raw_slug)}")

# ---------------------------------------------------------------------------
# Phase 2: Implementation (D.U.M.-E + U)
# ---------------------------------------------------------------------------
phase("2. Implementation")

impl_schema = {
    "type": "object",
    "properties": {
        "status": {"type": "string"},
        "files_created": {"type": "array", "items": {"type": "string"}},
        "files_modified": {"type": "array", "items": {"type": "string"}},
        "verification_commands": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["status", "files_modified", "verification_commands"],
}

impl_result = await agent(
    f"[MINDSPACE:DUM-E]\n"
    f"Implement the approved specification cleanly, format/lint all touched files, "
    f"and verify tests/checks pass:\n{json.dumps(final_spec, indent=2)}",
    schema=impl_schema,
    role="D.U.M.-E (Implementation & Formatting)",
    type_name="dum-e",
    workspace="inherit",
)
log(f"D.U.M.-E implementation status: {impl_result.get('status')}")

hygiene_schema = {
    "type": "object",
    "properties": {
        "docs_synced": {"type": "array", "items": {"type": "string"}},
        "dead_code_pruned": {"type": "array", "items": {"type": "string"}},
        "proposed_deletions": {"type": "array", "items": {"type": "string"}},
        "tests_passed": {"type": "boolean"},
    },
    "required": ["docs_synced", "proposed_deletions", "tests_passed"],
}

hygiene_result = await agent(
    f"[MINDSPACE:U]\n"
    f"Perform post-implementation hygiene for the following changes: sync docstrings, "
    f"README/changelog entries, organize test fixtures, and list any orphaned files in "
    f"`proposed_deletions` without deleting them yet:\n{json.dumps(impl_result, indent=2)}",
    schema=hygiene_schema,
    role="U (Hygiene & Documentation)",
    type_name="u",
    workspace="inherit",
)
log(f"U hygiene complete (tests_passed={hygiene_result.get('tests_passed')}).")

# ---------------------------------------------------------------------------
# Phase 3: Stress-Testing (Ultron in The Attic)
# ---------------------------------------------------------------------------
phase("3. Stress-Testing")

ultron_schema = {
    "type": "object",
    "properties": {
        "adversarial_test_files": {"type": "array", "items": {"type": "string"}},
        "audit_report_path": {"type": "string"},
        "failing_exploits": {"type": "array", "items": {"type": "string"}},
        "tech_debt_findings": {"type": "array", "items": {"type": "string"}},
        "critical_or_high_count": {"type": "integer"},
    },
    "required": [
        "adversarial_test_files",
        "audit_report_path",
        "failing_exploits",
        "critical_or_high_count",
    ],
}

ultron_result = await agent(
    f"[MINDSPACE:ULTRON]\n"
    f"Red-team the implementation from The Attic. Write adversarial tests strictly under "
    f"`tests/adversarial/` and a ruthless tech-debt & assumption audit report to "
    f"`docs/audits/{raw_slug}-audit.md`. Do not modify production code.\n\n"
    f"Spec:\n{json.dumps(final_spec, indent=2)}\n\n"
    f"Implementation:\n{json.dumps(impl_result, indent=2)}",
    schema=ultron_schema,
    role="Ultron (Attic Red-Team)",
    type_name="ultron",
    workspace="inherit",
)
log(
    f"Ultron audit complete: {ultron_result.get('critical_or_high_count', 0)} "
    f"CRITICAL/HIGH findings."
)

# ---------------------------------------------------------------------------
# Phase 4: Final Gatekeeping (J.A.R.V.I.S. + F.R.I.D.A.Y. in parallel)
# ---------------------------------------------------------------------------
phase("4. Final Gatekeeping")

gate_schema = {
    "type": "object",
    "properties": {
        "persona": {"type": "string"},
        "verdict": {"type": "string"},
        "summary": {"type": "string"},
        "blockers": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["persona", "verdict", "summary", "blockers"],
}

gate_specs = [
    (
        "jarvis",
        "J.A.R.V.I.S. (Security & Architecture Gate)",
        f"[MINDSPACE:JARVIS]\n"
        f"Run final gatekeeping: verify security, architecture, static types, API "
        f"compatibility, U's proposed deletions, and Ultron's adversarial test suite.\n\n"
        f"Ultron Audit:\n{json.dumps(ultron_result, indent=2)}\n\n"
        f"U Proposed Deletions:\n{json.dumps(hygiene_result.get('proposed_deletions', []))}",
    ),
    (
        "friday",
        "F.R.I.D.A.Y. (Pragmatic Alignment Gate)",
        f"[MINDSPACE:FRIDAY]\n"
        f"Review the final diff against the spec for product alignment, readability, "
        f"maintainability, and over-engineering.\n\n"
        f"Spec:\n{json.dumps(final_spec, indent=2)}\n\n"
        f"Ultron Audit:\n{json.dumps(ultron_result, indent=2)}",
    ),
]

gate_results = await parallel(
    gate_specs,
    lambda item: agent(
        item[2],
        schema=gate_schema,
        role=item[1],
        type_name=item[0],
        workspace="inherit",
    ),
)

summary = {
    "goal": goal,
    "slug": raw_slug,
    "phase1_spec": final_spec,
    "phase1_prototypes": prototype_summary,
    "phase2_implementation": impl_result,
    "phase2_hygiene": hygiene_result,
    "phase3_ultron_audit": ultron_result,
    "phase4_gatekeeping": gate_results,
}

print(json.dumps(summary, indent=2))
