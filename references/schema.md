# Schemas

This document defines the JSON shapes used by the adversary-plan-refiner loop. Markdown files such as `plan.md` are the human-readable outputs; the corresponding `.json` files exist so scripts can parse them deterministically.

## `plan.json`

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["ask", "summary", "goals", "steps", "dependencies", "risks", "success_criteria", "effort_estimate"],
  "properties": {
    "ask": { "type": "string", "description": "The original user request being planned." },
    "summary": { "type": "string", "description": "One-paragraph summary of the plan." },
    "goals": {
      "type": "array",
      "items": { "type": "string" },
      "description": "High-level objectives this plan achieves."
    },
    "steps": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["id", "title", "description", "owner", "acceptance_criteria", "depends_on"],
        "properties": {
          "id": { "type": "string" },
          "title": { "type": "string" },
          "description": { "type": "string" },
          "owner": { "type": "string", "description": "Role or team responsible." },
          "acceptance_criteria": { "type": "array", "items": { "type": "string" } },
          "depends_on": { "type": "array", "items": { "type": "string" } }
        }
      }
    },
    "dependencies": {
      "type": "array",
      "items": { "type": "string" },
      "description": "External systems, libraries, approvals, or prerequisites."
    },
    "risks": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["risk", "mitigation", "impact"],
        "properties": {
          "risk": { "type": "string" },
          "mitigation": { "type": "string" },
          "impact": { "type": "string", "enum": ["low", "medium", "high", "critical"] }
        }
      }
    },
    "success_criteria": {
      "type": "array",
      "items": { "type": "string" },
      "description": "Observable conditions that prove the plan succeeded."
    },
    "effort_estimate": {
      "type": "object",
      "required": ["duration", "confidence"],
      "properties": {
        "duration": { "type": "string", "description": "Human-readable estimate, e.g. '2-3 weeks'" },
        "confidence": { "type": "string", "enum": ["low", "medium", "high"] }
      }
    }
  }
}
```

## `evaluation.json`

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["overall_confidence", "pass", "scores", "findings", "rewrite_instructions"],
  "properties": {
    "overall_confidence": {
      "type": "number",
      "minimum": 0,
      "maximum": 1,
      "description": "Aggregate confidence that the plan is ready to execute."
    },
    "pass": {
      "type": "boolean",
      "description": "Advisory only. The loop ignores this field and recomputes the pass decision from scores/findings/confidence."
    },
    "scores": {
      "type": "object",
      "required": ["completeness", "feasibility", "correctness", "edge_cases", "dependencies", "clarity"],
      "properties": {
        "completeness": { "type": "integer", "minimum": 1, "maximum": 5 },
        "feasibility": { "type": "integer", "minimum": 1, "maximum": 5 },
        "correctness": { "type": "integer", "minimum": 1, "maximum": 5 },
        "edge_cases": { "type": "integer", "minimum": 1, "maximum": 5 },
        "dependencies": { "type": "integer", "minimum": 1, "maximum": 5 },
        "clarity": { "type": "integer", "minimum": 1, "maximum": 5 }
      }
    },
    "findings": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["severity", "category", "description", "evidence"],
        "properties": {
          "severity": { "type": "string", "enum": ["critical", "high", "medium", "low"] },
          "category": { "type": "string", "enum": ["completeness", "feasibility", "correctness", "edge_cases", "dependencies", "clarity"] },
          "description": { "type": "string", "description": "What is wrong and why it matters." },
          "evidence": { "type": "string", "description": "Exact quote or reference from the plan that supports the finding." }
        }
      }
    },
    "rewrite_instructions": {
      "type": "string",
      "description": "Concise guidance the generator should follow when rewriting the plan."
    }
  }
}
```

## Strong-pass conditions (computed by `loop.py`, not by the model)

The model's self-reported `pass` field is intentionally **ignored** — it is
unreliable and often inflated. The loop recomputes the pass decision from the
scores/findings/confidence the evaluator emits. A verdict is treated as a
strong pass only when all of the following hold:

- `overall_confidence >= 0.95`
- Every score in `scores` is `>= 4`
- No findings with `severity == "critical"`

## Soft-pass conditions (stall escape hatch)

When the refiner returns an unchanged plan across two iterations (no progress),
the loop would otherwise stop on an un-passed plan. To avoid regressing a plan
that is already good enough, the loop accepts it as a `soft_pass` when:

- `overall_confidence >= 0.85`
- Every score in `scores` is `>= 4`
- No findings with `severity == "critical"`

If a no-progress iteration does not meet the soft-pass bar, the loop stops with
reason `no_progress` and surfaces the **best** iteration so far (highest
confidence with no critical findings), not necessarily the last one.

## `context.jsonl`

Each line is a JSON object:

```json
{
  "cache_key": "sha256-of-stable-inputs",
  "iteration": 1,
  "role": "generator|evaluator|refiner",
  "input_digest": "sha256-of-prompt-and-context",
  "output_dir": "path/to/output-dir",
  "created_at": "2026-06-15T14:00:00Z"
}
```

The cache key covers the user's ask, constraints, context-file list, and all previous plans/evaluations. The loop uses it to decide whether the same input has already been processed.

`output_dir` is the directory holding the role's output files (previously
`output_file`, whose value was also a directory despite the name). Legacy
entries with `output_file` are still read for backward compatibility.

## `evaluation_log.json`

```json
{
  "ask": "...",
  "max_iterations": 5,
  "iterations": [
    {
      "iteration": 1,
      "plan_digest": "sha256",
      "evaluation": { ...evaluation.json object... },
      "passed": false
    }
  ],
  "final_passed": false,
  "selected_iteration": 2,
  "final_plan": "path/to/plan.md",
  "stopped_reason": "pass|soft_pass|max_iterations|no_progress"
}
```

`selected_iteration` is the iteration whose plan was surfaced as final — chosen
by best confidence (with no critical findings) rather than simply the last
iteration, so a later regression is never the plan the user receives.

## `evals/evals.json`

Used for testing the skill with example user asks.

```json
{
  "skill_name": "adversary-plan-refiner",
  "evals": [
    {
      "id": 1,
      "prompt": "Build a feature that lets users export their data as CSV.",
      "expected_output": "A complete implementation plan with steps, dependencies, risks, and success criteria.",
      "files": []
    }
  ]
}
```
