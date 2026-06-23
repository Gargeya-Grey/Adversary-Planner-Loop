from __future__ import annotations

import json
from typing import Any
from .base_task import AdversarialTask
from cache import robust_json_loads


# Compact schemas inlined into prompts so the model always sees the exact shape
# it must emit, regardless of working directory or whether references/schema.md
# is resolvable from the agent's context.
_PLAN_JSON_SCHEMA = """{
  "ask": "string — the original user request being planned.",
  "summary": "string — one-paragraph summary of the plan.",
  "goals": ["string", ...],
  "steps": [
    {
      "id": "string",
      "title": "string",
      "description": "string",
      "owner": "string — role or team responsible.",
      "acceptance_criteria": ["string", ...],
      "depends_on": ["string", ...]
    }
  ],
  "dependencies": ["string", ...],
  "risks": [
    { "risk": "string", "mitigation": "string", "impact": "low|medium|high|critical" }
  ],
  "success_criteria": ["string", ...],
  "effort_estimate": { "duration": "string e.g. '2-3 weeks'", "confidence": "low|medium|high" }
}"""

_EVALUATION_JSON_SCHEMA = """{
  "overall_confidence": "number 0..1 — aggregate confidence the plan is ready to execute.",
  "pass": "boolean — ADVISORY ONLY; the loop recomputes pass from scores/findings.",
  "scores": {
    "completeness": "integer 1..5",
    "feasibility": "integer 1..5",
    "correctness": "integer 1..5",
    "edge_cases": "integer 1..5",
    "dependencies": "integer 1..5",
    "clarity": "integer 1..5"
  },
  "findings": [
    {
      "severity": "critical|high|medium|low",
      "category": "completeness|feasibility|correctness|edge_cases|dependencies|clarity",
      "description": "string — what is wrong and why it matters.",
      "evidence": "string — exact quote or reference from the plan."
    }
  ],
  "rewrite_instructions": "string — concise guidance for the generator if the plan did not pass."
}"""


class PlanRefinerTask(AdversarialTask):
    
    def expected_generator_outputs(self) -> list[str]:
        return ["plan.md", "plan.json"]

    def expected_evaluator_outputs(self) -> list[str]:
        return ["evaluation.json"]

    def get_generator_prompt(self, ask: str, constraints: list[str], context: dict[str, str]) -> str:
        prompt = f"""You are a senior staff engineer writing an implementation plan for the following request.

REQUEST:
{ask}
"""
        if constraints:
            prompt += "\nCONSTRAINTS:\n" + "\n".join(f"- {c}" for c in constraints) + "\n"
        if context:
            prompt += "\nCONTEXT FILES:\n"
            for name, content in context.items():
                prompt += f"\n--- {name} ---\n{content}\n"
        prompt += f"""
Your task is to produce a complete, actionable implementation plan. The plan must be good enough that a strict, unbiased senior engineer auditing it for perfection would rate it highly on every dimension.

Output two files:
1. plan.md — a clear, well-structured markdown plan.
2. plan.json — the same plan in the exact JSON schema below.

Use this structure for plan.md:
# [Plan title]
## Summary
## Goals
## Steps
### Step N: [title]
- Description
- Owner
- Acceptance criteria
- Depends on
## Dependencies
## Risks
## Success criteria
## Effort estimate

plan.json must match this schema exactly (all fields required):
```json
{_PLAN_JSON_SCHEMA}
```

Guidelines:
- Break the work into concrete, ordered steps.
- Assign an owner to each step.
- List explicit acceptance criteria for each step.
- Identify dependencies and external blockers.
- Identify risks and mitigations, including edge cases.
- Include observable success criteria.
- Provide a realistic effort estimate with confidence level.
- Do not omit sections. A plan missing any required section will fail evaluation.

Please present the files in your response using clear markdown code blocks, labeled like this:

```markdown:plan.md
# Plan Title
...
```

```json:plan.json
{{
  ...
}}
```

Write plan.json now and save it alongside plan.md.
"""
        return prompt

    def get_evaluator_prompt(self, ask: str, constraints: list[str], generated_outputs: dict[str, str], context: dict[str, str]) -> str:
        plan_md = generated_outputs.get("plan.md", "")
        plan_json_str = generated_outputs.get("plan.json", "{}")
        try:
            plan_json = robust_json_loads(plan_json_str)
        except json.JSONDecodeError:
            plan_json = {"error": "Invalid JSON produced by generator."}

        constraints_block = "\nCONSTRAINTS (the plan MUST respect every one of these; flag any violation as a critical finding):\n" + "\n".join(f"- {c}" for c in constraints) + "\n" if constraints else ""
        context_block = ""
        if context:
            context_block = "\nCONTEXT FILES (ground truth the plan must be consistent with):\n"
            for name, content in context.items():
                context_block += f"\n--- {name} ---\n{content}\n"

        if not plan_json_str or plan_json_str == "{}":
            plan_json_note = "\nNOTE: The plan has no plan.json (markdown-only draft). Judge the plan from plan.md; score the JSON completeness accordingly if the schema requires it.\n"
        else:
            plan_json_note = ""

        return f"""You are an INDEPENDENT, unbiased, strict intellectual-threshold checker reviewing an implementation plan. Your only goal is perfection: the plan must be complete, feasible, correct, and clearly written before it can pass.

You are not anti-generator. You are fair. Every criticism must cite specific evidence from the plan. If the plan is genuinely excellent, you must say so and assign high scores.

IMPORTANT - Independence: You are reviewing this plan adversarially and must judge it as if you did not write it. Do not give the plan credit for anything it does not explicitly demonstrate. Be willing to fail it. At the same time, do not invent flaws that are not supported by evidence from the plan.

REQUEST:
{ask}{constraints_block}{context_block}

PLAN (markdown):
{plan_md}{plan_json_note}

PLAN (structured JSON):
{json.dumps(plan_json, indent=2)}

Evaluate the plan on these six dimensions. Score each 1–5, where 5 means essentially flawless:
1. Completeness — all sections present, no missing work, no hand-waving.
2. Feasibility — steps are realistic given the request and constraints.
3. Correctness — the approach would actually solve the request and respects every constraint.
4. Edge cases — failure modes, rollback, observability, and unusual inputs are handled.
5. Dependencies — external systems, approvals, prerequisites are identified.
6. Clarity — any competent engineer can read the plan and act on it.

Score the dimensions yourself; do NOT assume the generator's confidence is correct. A plan with vague acceptance criteria, missing rollback, unhandled edge cases, a violated constraint, or underestimated effort should score low. If the plan is genuinely solid, score it accordingly.

Output a single JSON object matching this schema exactly (all fields required):
```json
{_EVALUATION_JSON_SCHEMA}
```
The `pass` field is ADVISORY ONLY — the loop recomputes the pass decision from your scores/findings/confidence, so score honestly rather than gaming the pass flag.

Write evaluation.json now.
"""

    def get_refiner_prompt(self, ask: str, constraints: list[str], generated_outputs: dict[str, str], evaluation: dict[str, Any], context: dict[str, str], history: list[dict[str, Any]]) -> str:
        prior_plan_md = generated_outputs.get("plan.md", "")
        prior_plan_json_str = generated_outputs.get("plan.json", "{}")
        try:
            prior_plan_json = robust_json_loads(prior_plan_json_str)
        except json.JSONDecodeError:
            prior_plan_json = {"error": "Invalid JSON produced by generator."}

        constraints_block = "\nCONSTRAINTS (the plan MUST respect every one of these):\n" + "\n".join(f"- {c}" for c in constraints) + "\n" if constraints else ""
        context_block = ""
        if context:
            context_block = "\nCONTEXT FILES:\n"
            for name, content in context.items():
                context_block += f"\n--- {name} ---\n{content}\n"

        # Render prior iterations so the refiner does not reintroduce findings
        # that were already resolved in an earlier iteration (avoids ping-pong).
        history_block = ""
        if history:
            lines = ["\nPRIOR ITERATIONS (do not reintroduce findings already resolved here):\n"]
            for h in history:
                ev = h.get("evaluation", {}) or {}
                scores = ev.get("scores", {}) if isinstance(ev, dict) else {}
                findings = ev.get("findings", []) if isinstance(ev, dict) else []
                finding_descs = [f.get("description", "")[:160] for f in findings if isinstance(f, dict)]
                lines.append(f"- Iteration {h.get('iteration')}: confidence={ev.get('overall_confidence')}, "
                              f"scores={scores}, passed={h.get('passed')}.")
                if finding_descs:
                    lines.append("    Findings: " + " | ".join(finding_descs))
            history_block = "\n".join(lines) + "\n"

        return f"""You are a senior staff engineer rewriting an implementation plan based on rigorous evaluator feedback. Your goal is a plan so complete, feasible, and clear that the evaluator would grant a strong-confidence pass.

REQUEST:
{ask}{constraints_block}{context_block}{history_block}

PREVIOUS PLAN (markdown):
{prior_plan_md}

PREVIOUS PLAN (structured JSON):
{json.dumps(prior_plan_json, indent=2)}

EVALUATOR FEEDBACK:
- Overall confidence: {evaluation.get("overall_confidence")}
- Pass: {evaluation.get("pass")}
- Scores: {json.dumps(evaluation.get("scores", {}), indent=2)}
- Findings:
{json.dumps(evaluation.get("findings", []), indent=2)}

REWRITE INSTRUCTIONS FROM EVALUATOR:
{evaluation.get("rewrite_instructions", "")}

Your task:
1. Address every finding, especially critical and high severity items.
2. Preserve what was already good; do not weaken the plan. In particular, do NOT reintroduce a finding that appears in the PRIOR ITERATIONS list — that regresses work already done.
3. Keep all required sections from the schema below.
4. Make acceptance criteria specific and observable.
5. Add missing edge cases, dependencies, risks, or success criteria.
6. If the evaluator marked effort or feasibility concerns, revise the estimate or break steps down further.
7. Ensure the plan respects every constraint listed above.

plan.json must match this schema exactly (all fields required):
```json
{_PLAN_JSON_SCHEMA}
```

Output two files:
1. plan.md — the rewritten markdown plan.
2. plan.json — the rewritten plan in the exact JSON schema above.

Please present the files in your response using clear markdown code blocks, labeled like this:

```markdown:plan.md
# Plan Title
...
```

```json:plan.json
{{
  ...
}}
```

Write both files now.
"""

    def required_evaluation_fields(self) -> list[str]:
        return ["overall_confidence", "scores", "findings"]

    def _confidence(self, evaluation: dict[str, Any]) -> float:
        try:
            return float(evaluation.get("overall_confidence", 0))
        except (ValueError, TypeError):
            return 0.0

    def _scores(self, evaluation: dict[str, Any]) -> dict[str, int] | None:
        scores = evaluation.get("scores")
        if not isinstance(scores, dict):
            return None
        required = ["completeness", "feasibility", "correctness", "edge_cases", "dependencies", "clarity"]
        parsed: dict[str, int] = {}
        for k in required:
            try:
                parsed[k] = int(scores.get(k, 0))
            except (ValueError, TypeError):
                return None
        return parsed

    def _has_critical(self, evaluation: dict[str, Any]) -> bool:
        findings = evaluation.get("findings")
        if not isinstance(findings, list):
            # Missing/invalid findings is treated as not-critical so a minimal
            # high-confidence eval can still pass; scores drive the decision.
            return False
        return any(isinstance(f, dict) and f.get("severity") == "critical" for f in findings)

    def is_strong_pass(self, evaluation: dict[str, Any]) -> bool:
        """Strong pass, derived from scores/findings/confidence.

        The model's self-reported ``pass`` field is intentionally ignored — it
        is unreliable and often inflated. The pass decision is recomputed here.
        """
        if not isinstance(evaluation, dict):
            return False
        if self._confidence(evaluation) < 0.95:
            return False
        scores = self._scores(evaluation)
        if scores is None:
            return False
        if any(v < 4 for v in scores.values()):
            return False
        if self._has_critical(evaluation):
            return False
        return True

    def is_soft_pass(self, evaluation: dict[str, Any]) -> bool:
        """Relaxed acceptance used when the loop stalls (no-progress).

        True when there are no critical findings, every score is at least 4,
        and confidence is at least 0.85 — strong enough to ship without
        risking a regression from further refines.
        """
        if not isinstance(evaluation, dict):
            return False
        if self._confidence(evaluation) < 0.85:
            return False
        scores = self._scores(evaluation)
        if scores is None:
            return False
        if any(v < 4 for v in scores.values()):
            return False
        if self._has_critical(evaluation):
            return False
        return True
