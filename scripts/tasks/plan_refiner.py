from __future__ import annotations

import json
from typing import Any
from .base_task import AdversarialTask
from cache import robust_json_loads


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
        prompt += """
Your task is to produce a complete, actionable implementation plan. The plan must be good enough that a strict, unbiased senior engineer auditing it for perfection would rate it highly on every dimension.

Output two files:
1. plan.md — a clear, well-structured markdown plan.
2. plan.json — the same plan in the exact JSON schema defined in references/schema.md.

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
{
  ...
}
```

Write plan.json now and save it alongside plan.md.
"""
        return prompt

    def get_evaluator_prompt(self, ask: str, generated_outputs: dict[str, str]) -> str:
        plan_md = generated_outputs.get("plan.md", "")
        plan_json_str = generated_outputs.get("plan.json", "{}")
        try:
            plan_json = robust_json_loads(plan_json_str)
        except json.JSONDecodeError:
            plan_json = {"error": "Invalid JSON produced by generator."}

        return f"""You are an unbiased, strict intellectual-threshold checker reviewing an implementation plan. Your only goal is perfection: the plan must be complete, feasible, correct, and clearly written before it can pass.

You are not anti-generator. You are fair. Every criticism must cite specific evidence from the plan. If the plan is genuinely excellent, you must say so and grant a strong-confidence pass.

REQUEST:
{ask}

PLAN (markdown):
{plan_md}

PLAN (structured JSON):
{json.dumps(plan_json, indent=2)}

Evaluate the plan on these six dimensions. Score each 1–5, where 5 means essentially flawless:
1. Completeness — all sections present, no missing work, no hand-waving.
2. Feasibility — steps are realistic given the request and constraints.
3. Correctness — the approach would actually solve the request.
4. Edge cases — failure modes, rollback, observability, and unusual inputs are handled.
5. Dependencies — external systems, approvals, prerequisites are identified.
6. Clarity — any competent engineer can read the plan and act on it.

Output a single JSON object matching the `evaluation.json` schema in references/schema.md. Required fields:
- overall_confidence: number from 0 to 1
- pass: boolean, true only if overall_confidence >= 0.95, every score >= 4, and no critical findings remain
- scores: object with the six integer scores
- findings: array of findings; each must have severity (critical/high/medium/low), category, description, and evidence (a direct quote or reference from the plan)
- rewrite_instructions: concise guidance for the generator if the plan did not pass

Be strict. A plan with vague acceptance criteria, missing rollback, unhandled edge cases, or underestimated effort should not pass. At the same time, do not invent flaws. If the plan is solid, pass it with confidence >= 0.95.

Write evaluation.json now.
"""

    def get_refiner_prompt(self, ask: str, generated_outputs: dict[str, str], evaluation: dict[str, Any]) -> str:
        prior_plan_md = generated_outputs.get("plan.md", "")
        prior_plan_json_str = generated_outputs.get("plan.json", "{}")
        try:
            prior_plan_json = robust_json_loads(prior_plan_json_str)
        except json.JSONDecodeError:
            prior_plan_json = {"error": "Invalid JSON produced by generator."}

        return f"""You are a senior staff engineer rewriting an implementation plan based on rigorous evaluator feedback. Your goal is a plan so complete, feasible, and clear that the evaluator would grant a strong-confidence pass.

REQUEST:
{ask}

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
2. Preserve what was already good; do not weaken the plan.
3. Keep all required sections from the schema in references/schema.md.
4. Make acceptance criteria specific and observable.
5. Add missing edge cases, dependencies, risks, or success criteria.
6. If the evaluator marked effort or feasibility concerns, revise the estimate or break steps down further.

Output two files:
1. plan.md — the rewritten markdown plan.
2. plan.json — the rewritten plan in the exact JSON schema defined in references/schema.md.

Please present the files in your response using clear markdown code blocks, labeled like this:

```markdown:plan.md
# Plan Title
...
```

```json:plan.json
{
  ...
}
```

Write both files now.
"""

    def is_strong_pass(self, evaluation: dict[str, Any]) -> bool:
        if not isinstance(evaluation, dict):
            return False
        if not evaluation.get("pass"):
            return False
        
        try:
            confidence = float(evaluation.get("overall_confidence", 0))
        except (ValueError, TypeError):
            return False
        if confidence < 0.95:
            return False

        scores = evaluation.get("scores")
        if not isinstance(scores, dict):
            return False

        required_scores = ["completeness", "feasibility", "correctness", "edge_cases", "dependencies", "clarity"]
        for k in required_scores:
            try:
                score = int(scores.get(k, 0))
            except (ValueError, TypeError):
                return False
            if score < 4:
                return False

        findings = evaluation.get("findings")
        if not isinstance(findings, list):
            return False

        for f in findings:
            if not isinstance(f, dict):
                continue
            if f.get("severity") == "critical":
                return False

        return True
