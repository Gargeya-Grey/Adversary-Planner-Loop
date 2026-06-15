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

1. Run the main orchestrator loop in the `generate` phase:
   ```bash
   python scripts/loop.py --task plan_refiner --ask "Build a feature that lets users export their data as CSV."
   ```
2. Follow the printed prompts to run the LLM generator, save its plan to disk, and run the script again to start the evaluator step. The agent automates this looping process entirely in the background.

## Caching

The loop caches stable context in `context.jsonl` so you do not pay repeatedly for the same tokens. If the inputs are unchanged, the loop reads the cached LLM response instead of asking again.

## Files you will use

- `scripts/loop.py` — main entry point orchestration loop
- `scripts/tasks/plan_refiner.py` — implementation of the plan refiner task
- `scripts/cache.py` — cache read/write helpers
- `references/schema.md` — JSON schemas

## Important constraints

- Do not hallucinate LLM outputs. Always call a real model and write its response to disk.
- Loop until the evaluator issues a strong-confidence pass or iteration budget (default 5) is exceeded.
- Present the final perfected plan (`plan.md`) to the user when finished.
