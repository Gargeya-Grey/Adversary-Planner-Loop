---
name: adversary
description: Conduct a rigorous peer-review and audit on an existing plan draft using an evaluator-refiner loop. Triggered on /adversary or when the user asks for a peer review, perfectionist audit, or verification of a plan draft.
---

# Adversary Skill

Audit and refine an existing implementation plan draft. This skill skips the initial generation phase, writes the pre-existing draft as the Iteration 1 output, and immediately starts the evaluator phase. The evaluator checks the draft for edge cases, missing rollbacks, risks, and completeness, then refines it.

## When to use

- The user wants a peer-review or perfectionist audit of an existing plan draft.
- The user uses the `/adversary <plan_draft>` slash command.
- The user wants their plan to be scrutinized for edge cases, risks, and dependencies before execution.

## Quick start

1. Run the main orchestrator loop, skipping generation to evaluate the existing draft directly:
   - Save the user's plan draft as the output file in `iteration-1/generator/plan.md`.
   - Run the orchestrator loop starting in the `evaluate` phase:
     ```bash
     python scripts/loop.py --task plan_refiner --ask "Review the plan draft" --output-dir ./run
     ```
2. The agent automatically runs the loop in the background, reading the evaluation findings, generating refined versions, and evaluating them until a pass is achieved.

## Caching

The loop caches stable context in `context.jsonl` so you do not pay repeatedly for the same tokens. If the inputs are unchanged, the loop reads the cached LLM response instead of asking again.

## Files you will use

- `scripts/loop.py` — main entry point orchestration loop
- `scripts/tasks/plan_refiner.py` — implementation of the plan refiner task
- `scripts/cache.py` — cache read/write helpers
- `references/schema.md` — JSON schemas

## Important constraints

- Ensure the loop immediately triggers evaluation on the user's draft instead of generating a new plan from scratch.
- Loop until the evaluator issues a strong-confidence pass or iteration budget (default 5) is exceeded.
- Present the final audited and refined plan to the user.
