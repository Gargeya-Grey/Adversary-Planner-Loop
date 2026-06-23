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

### Automated mode (Python 3.9+)

1. Run the main orchestrator loop, skipping generation to evaluate the existing draft directly:
   - Save the user's plan draft as the output files in `iteration-1/generator/plan.md` and `iteration-1/generator/plan.json` (use the JSON schema in `references/schema.md`). If only markdown is available, create a minimal `plan.json` with the same content.
   - Run the orchestrator loop starting in the `evaluate` phase by passing `--start-phase evaluate`:
     ```bash
     python scripts/loop.py --task plan_refiner --ask "Review the plan draft" --start-phase evaluate --output-dir ./run
     ```
2. The agent automatically runs the loop in the background, reading the evaluation findings, generating refined versions, and evaluating them until a pass is achieved.

### Manual mode (no Python)

If Python is not available, execute the adversary loop entirely in your conversation context. Read the full manual execution instructions from the `README.md` section "Manual Execution (No Python Fallback)" — especially the **state tracking**, **pass computation**, and **prompt templates**. The key difference for `/adversary` mode:

1. Set phase = `evaluate` and iteration = 1.
2. Read the evaluator prompt template from README.md, substituting the user's plan draft.
3. Show the evaluator prompt to your LLM, capture the `evaluation.json`.
4. Show the refiner prompt to your LLM, capture the new `plan.md` / `plan.json`.
5. Compute pass / fail from the evaluation data (not the model's self-report).
6. Repeat evaluate→refine until strong pass or max iterations.
7. Present the final plan to the user.

## Independence of the evaluator

For the adversarial audit to be honest, the evaluator must NOT share context with the generator/refiner. Run the evaluator as a separate agent invocation (ideally a different model, or at minimum a fresh context that has never seen the generator prompt). If the same context is reused, the evaluator tends to be biased toward the plan it just watched being written and the "honest pass" is not honest.

## Caching

The loop caches stable context in `context.jsonl` so you do not pay repeatedly for the same tokens. If the inputs are unchanged, the loop reads the cached LLM response instead of asking again.

## Files you will use (automated mode only)

These files are only relevant when Python is available. In manual mode, skip these — execute the prompts in-context instead.

- `scripts/loop.py` — main entry point orchestration loop
- `scripts/tasks/plan_refiner.py` — implementation of the plan refiner task
- `scripts/cache.py` — cache read/write helpers
- `references/schema.md` — JSON schemas (read these in manual mode too for the schema definitions)

## Important constraints

- Ensure the loop immediately triggers evaluation on the user's draft instead of generating a new plan from scratch.
- Loop until the evaluator issues a strong-confidence pass or iteration budget (default 5) is exceeded.
- Present the final audited plan to the user when finished.
