---
name: refine
description: Generate and refine a new implementation plan from scratch using an autonomous generator-evaluator-feedback loop. Triggered on /refine or when the user asks for a plan, spec, or task breakdown from scratch.
---

# Refine Skill

Generate and refine a complete implementation plan from a high-level user request. The loop keeps a generator agent writing the plan and an evaluator agent auditing it for perfection. The loop stops only when the evaluator issues a strong-confidence pass, the iteration budget runs out, or progress stalls.

## When to use

- The user asks to write an implementation plan, task breakdown, or spec from scratch.
- The user uses the `/refine <request>` slash command.
- The user wants the plan to be heavily audited and refined before they review it.

## Quick start

First check if Python 3.9+ is available — see the **Execution Mode** section in `README.md` for the decision tree.

### Automated mode (Python 3.9+)

1. Run the main orchestrator loop in the `generate` phase (use `--output-dir ./run` to keep iteration files out of your repo root):
   ```bash
   python scripts/loop.py --task plan_refiner --ask "Build a feature that lets users export their data as CSV." --output-dir ./run
   ```
2. Follow the printed prompts to run the LLM generator, save its plan to disk, and run the script again to start the evaluator step. The agent automates this looping process entirely in the background.

### Manual mode (no Python)

If Python is not available, execute the adversary loop entirely in your conversation context. Read the full manual execution instructions from the `README.md` section "Manual Execution (No Python Fallback)" — especially the **state tracking**, **pass computation**, and **prompt templates**.

1. Set phase = `generate` and iteration = 1.
2. Read the generator prompt template from README.md, substituting the user's feature request.
3. Show the generator prompt to your LLM, capture the `plan.md` and `plan.json`.
4. Show the evaluator prompt to your LLM, capture the `evaluation.json`.
5. Show the refiner prompt to your LLM, capture the new `plan.md` / `plan.json`.
6. Compute pass / fail from the evaluation data (not the model's self-report).
7. Repeat evaluate→refine until strong pass or max iterations.
8. Present the final plan to the user.

## Caching

The loop caches stable context in `context.jsonl` so you do not pay repeatedly for the same tokens. If the inputs are unchanged, the loop reads the cached LLM response instead of asking again.

## Files you will use (automated mode only)

These files are only relevant when Python is available. In manual mode, skip these — execute the prompts in-context instead.

- `scripts/loop.py` — main entry point orchestration loop
- `scripts/tasks/plan_refiner.py` — implementation of the plan refiner task
- `scripts/cache.py` — cache read/write helpers
- `references/schema.md` — JSON schemas (read these in manual mode too for the schema definitions)

## Important constraints

- Do not hallucinate LLM outputs. Always call a real model. In automated mode, write its response to disk; in manual mode, store it in your conversation context.
- Loop until the evaluator issues a strong-confidence pass or iteration budget (default 5) is exceeded.
- Present the final plan to the user when finished.
