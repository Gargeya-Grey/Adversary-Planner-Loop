# Adversary Framework

A provider-agnostic, reusable framework for refining engineering outputs through strict generator–evaluator feedback loops. It does **not** call any LLM itself; instead, it produces structured prompts and JSON schemas so any AI agent, editor, or CLI harness can run the loop with the model of its choice.

The flagship plugin included is the **Plan Refiner**, which guarantees high-quality implementation plans, but the framework is architected to easily support other adversarial tasks like Code Review, Security Audits, and Architecture Design.

---

## Execution Mode

This framework can run in **Automated mode** (Python 3.9+ required) or **Manual mode** (no Python — agent executes phases in natural language). To decide which path to follow, check if Python is available:

```bash
python --version 2>/dev/null || python3 --version 2>/dev/null
```

- **Python 3.9+ detected** → use [Automated mode](#installation) — `pip install .` then `adversary-loop ...` or `python scripts/loop.py ...`
- **Not found / version < 3.9** → use [Manual mode](#manual-execution-no-python-fallback) — the agent reads the prompts below and executes the generate–evaluate–refine cycle without Python.

---

## Slash Commands: `/refine` vs `/adversary`

When installed in an agentic harness (like **Antigravity**), the framework registers two slash commands. They differ in **starting input**, **internal state flow**, and **use-case scenarios**:

| Command | Starting Phase | Primary Input | Use Case |
| :--- | :--- | :--- | :--- |
| **`/refine <request>`** | `generate` | Feature request / requirement | Starting a plan completely from scratch. |
| **`/adversary <plan_draft>`** | `evaluate` | Legacy plan / draft markdown | Auditing and polishing an existing plan. |

---

### Detailed Usage

#### `/refine <request>`
* **When to use**: Use this when you have a feature to build but have **no design or plan written yet**.
* **How it works**:
  1. The agent runs `loop.py` in the `generate` phase.
  2. The agent's LLM drafts a brand-new plan (`plan.md` and `plan.json`) based on the request.
  3. The agent passes this newly created plan to the evaluator, initiating the feedback loop.
* **Example**:
  ```markdown
  /refine Add OAuth2 login using existing database.
  ```

#### `/adversary <plan_draft>`
* **When to use**: Use this when **you (or another agent) have already written a draft plan** and want to check it for flaws.
* **How it works**:
  1. It skips the `generate` phase entirely.
  2. It writes your pasted text directly as the Iteration 1 plan outputs.
  3. It immediately runs the `evaluate` phase. The evaluator audits your draft for edge cases, missing rollbacks, risks, and completeness, then refines it.
* **Example**:
  ```markdown
  /adversary
  # User Role Export Plan
  - Step 1: Query active users in DB
  - Step 2: Write to user_export.csv
  ```

---

## Direct CLI Wrapper (`adversary-loop`)

To make the framework immediately accessible from any shell or external developer agent, the repository includes two wrapper scripts in the root directory:
- `adversary-loop` (Unix/macOS Bash script)
- `adversary-loop.cmd` (Windows Command script)

By adding the repository root folder to your system's `PATH` (or calling the script directly via its absolute path), you can invoke the orchestrator loop from anywhere:
```bash
adversary-loop --task plan_refiner --ask "Export CSV feature" --output-dir ./run
```

---

## Installation

The framework is pure Python (no dependencies). The easiest way for anyone to get the `adversary-loop` command available everywhere is:

```bash
pip install .
# or, isolated from the rest of your system:
pipx install .
```

After install, `adversary-loop` works from any directory:

```bash
adversary-loop --ask "Build a CSV export feature" --output-dir ./run
```

You can also run it without installing, directly from a checkout:

```bash
python scripts/loop.py --ask "Build a CSV export feature" --output-dir ./run
```

Requires Python 3.9+.

---

## Agentic Skill Integration Guide

The Adversary Framework is designed as a reusable **Agentic Skill**. AI agents discover, load, and execute the orchestrator loops autonomously by parsing this repository's `SKILL.md` (metadata triggers) and `README.md` (tool execution syntax).

### 1. Harness Discovery (terminal-based, any harness)
LLM-based developer agents (Claude Code, Cursor, Codex, or any terminal-driven agent) learn how to run the loop from the SKILL.md files. When tasked with planning or auditing, the agent calls the CLI and acts as the loop runner—reading the generated prompts, calling its own LLM, writing output files, and re-running the command until a pass is achieved:
```bash
adversary-loop --ask "<user_request>" --output-dir "<output_path>"
```
These harnesses are NOT auto-registered; they drive the loop through the terminal command above. (Install via `pip install .` first, or call `python scripts/loop.py` from a checkout.)

### 2. Gemini / Antigravity Harness Integration (auto-registered slash commands)
For the **Gemini / Antigravity** harness specifically, which supports native plugin directories and slash commands, an installer registers the skill as `adversary`:

* **/refine `<request>`** (Triggers the `adversary` skill in `generate` phase to plan from scratch).
* **/adversary `<plan_draft>`** (Triggers the `adversary` skill in `evaluate` phase to review/audit an existing draft).

> [!IMPORTANT]
> **The Autonomous Agent Loop**: Once you trigger `/refine` or `/adversary`, the loop is fully automated in the background. The agent will run the orchestrator script, read the generated prompts, call its internal LLM, write the output files (`plan.md`, `plan.json`, `evaluation.json`), and re-run the script. It repeats this cycle entirely in the background until the evaluator issues a strong-confidence pass. The final perfected plan is then written directly to your workspace.

#### Automated Plugin Installation:
Run the installer to copy the skill and register the commands in your local harness configuration:
```bash
python scripts/install_plugin.py
```
This registers the skill under the identifier `adversary` in your local plugins directory (`~/.gemini/config/plugins`).

|---

## Autonomous Agent Setup

This section tells an AI agent **precisely what to do** so the skills are registered and discoverable without any human involvement.

### 1. Check skill registration

Check which skill directories are recognized by your current harness. Common locations:

| Harness | Skill Directory | Mechanism |
| :--- | :--- | :--- |
| Warp / Oz | `.warp/skills/` | Place SKILL.md file in directory |
| Claude Code | `.claude/skills/` | Place SKILL.md file in directory |
| Cursor | `.cursor/rules/` | Place `.mdc` file in directory |
| Codex / OpenHands | `.openhands/instructions/` | Place instructions file in directory |
| Gemini / Antigravity | `~/.gemini/config/plugins/` | Run `install_plugin.py` |
| Generic (any MCP client) | `.mcp/skills/` | Register via MCP tool definition |

### 2. Copy SKILL.md files (for directory-based harnesses)

If the agent's harness uses a skill directory (e.g. `.agents/skills/`, `.warp/skills/`, `.claude/skills/`, `.cursor/rules/`):

```bash
# Unix (macOS/Linux)
mkdir -p <skill_dir>
cp skills/refine/SKILL.md <skill_dir>/refine-skills.md
cp skills/adversary/SKILL.md <skill_dir>/adversary-skills.md
```

```powershell
# Windows (PowerShell)
New-Item -ItemType Directory -Force -Path <skill_dir>
Copy-Item skills/refine/SKILL.md <skill_dir>/refine-skills.md
Copy-Item skills/adversary/SKILL.md <skill_dir>/adversary-skills.md
```

If the directory does not exist, create it first. The skill will be automatically discovered on the next agent interaction.

### 3. Install the CLI command (Python mode)

```bash
pip install .
adversary-loop --help  # Verify installation
```

### 4. (Alternative) Register via MCP

For MCP-compatible clients, define a tool pointing to this repository:

```json
{
  "mcpServers": {
    "adversary-loop": {
      "command": "adversary-loop",
      "args": ["--task", "{{TASK}}", "--ask", "{{ASK}}"]
    }
  }
}
```

(This requires Python 3.9+ on the MCP host.)

### 5. Verify discovery

Run a test prompt:

> /refine Build a CSV export feature

If the harness responds by entering the loop, the skill is registered correctly.

---

## Manual Execution (No Python Fallback)

If Python is not available (< 3.9 or not installed), the agent executes the adversary-plan-refiner loop **entirely in its own conversation context** without any Python scripts. The agent tracks state manually.

### State tracking

The agent maintains a running state document in its own context (e.g. a code block or a file like `loop_state.json` with at minimum):

```json
{
  "iteration": 1,
  "phase": "generate",
  "max_iterations": 5,
  "history": []
}
```

Each completed iteration appends a record: `{"iteration": N, "scores": {...}, "confidence": 0.0, "findings": [], "pass": false}`.

### Phase 1 — Generate

The agent calls its own LLM with the **generator prompt** below and saves the output as the iteration's `plan.md` and `plan.json`.

Follow the JSON schema (below) strictly when writing `plan.json`. The `plan.md` should be a human-readable markdown version of the same plan.

### Phase 2 — Evaluate

The agent calls its own LLM with the **evaluator prompt** below, passing the generated `plan.md` and `plan.json` as context. The LLM must produce an `evaluation.json` with scores (1–5), findings, and an `overall_confidence` (0.0–1.0).

### Phase 3 — Refine

The agent calls its own LLM with the **refiner prompt** below, passing the previous `plan.md`, the `evaluation.json` findings, and iteration history. The LLM produces a new `plan.md` and `plan.json`.

### Pass computation (strict, do not rely on the model's self-report)

The pass decision is **computed by the agent** from the evaluation data, not taken from the model:

- **Strong pass** (`is_strong_pass`): `overall_confidence >= 0.95` AND every score `>= 4` AND no finding has `severity = "critical"`.
- **Soft pass** (`is_soft_pass`): `overall_confidence >= 0.85` AND every score `>= 4` AND no finding has `severity = "critical"`. Used when the refined plan is identical to the previous iteration (stalled progress).

If strong pass is met → stop, present final plan.
If max_iterations or no_progress reached → select best iteration so far (highest confidence, no critical findings) and present that.
Otherwise → increment iteration counter, go back to Phase 2 (Evaluate) with the refined plan.

### Prompt templates

The agent substitutes actual values (the user's ask, constraints, context files, plan content, history) into each template. Read the exact JSON schemas from `references/schema.md`.

#### Generator Prompt

Paste the user's feature request into `REQUEST`, list constraints as bullet points, and include any context files. Substitute the schema from `references/schema.md` `## plan.json` where indicated.

```
You are a senior staff engineer writing an implementation plan for the following request.

REQUEST:
[user's ask]

CONSTRAINTS:
- [constraint 1]
- [constraint 2]

CONTEXT FILES:
--- filename.ext ---
[file content]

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
[INLINE THE plan.json SCHEMA FROM references/schema.md]

Guidelines:
- Break the work into concrete, ordered steps.
- Assign an owner to each step.
- List explicit acceptance criteria for each step.
- Identify dependencies and external blockers.
- Identify risks and mitigations, including edge cases.
- Include observable success criteria.
- Provide a realistic effort estimate with confidence level.
- Do not omit sections. A plan missing any required section will fail evaluation.
```

#### Evaluator Prompt

Pass the generated plan content (both plan.md and plan.json). Substitute the schema from `references/schema.md` `## evaluation.json`.

```
You are an INDEPENDENT, unbiased, strict intellectual-threshold checker reviewing an implementation plan. Your only goal is perfection: the plan must be complete, feasible, correct, and clearly written before it can pass.

IMPORTANT - Independence: You are reviewing this plan adversarially and must judge it as if you did not write it. Do not give the plan credit for anything it does not explicitly demonstrate. Be willing to fail it. At the same time, do not invent flaws that are not supported by evidence from the plan.

REQUEST:
[user's ask]

CONSTRAINTS:
- [constraint 1]

CONTEXT FILES:
--- filename.ext ---
[file content]

PLAN (markdown):
[content of plan.md]

PLAN (structured JSON):
[content of plan.json — pretty-printed as JSON]

Evaluate the plan on these six dimensions. Score each 1–5, where 5 means essentially flawless:
1. Completeness — all sections present, no missing work, no hand-waving.
2. Feasibility — steps are realistic given the request and constraints.
3. Correctness — the approach would actually solve the request and respects every constraint.
4. Edge cases — failure modes, rollback, observability, and unusual inputs are handled.
5. Dependencies — external systems, approvals, prerequisites are identified.
6. Clarity — any competent engineer can read the plan and act on it.

Output a single JSON object matching this schema exactly (all fields required):
[INLINE THE evaluation.json SCHEMA FROM references/schema.md]

The `pass` field is ADVISORY ONLY — the loop recomputes the pass decision from your scores/findings/confidence, so score honestly rather than gaming the pass flag.
```

#### Refiner Prompt

Pass the previous plan content, the evaluator's feedback, and formatted prior iteration history (see the history format section above).

```
You are a senior staff engineer rewriting an implementation plan based on rigorous evaluator feedback. Your goal is a plan so complete, feasible, and clear that the evaluator would grant a strong-confidence pass.

REQUEST:
[user's ask]

CONSTRAINTS:
- [constraint 1]

CONTEXT FILES:
--- filename.ext ---
[file content]

PRIOR ITERATIONS (do not reintroduce findings already resolved here):
- Iteration 1: confidence=0.72, scores=..., passed=False.
    Findings: ...

PREVIOUS PLAN (markdown):
[content of previous plan.md]

PREVIOUS PLAN (structured JSON):
[content of previous plan.json — pretty-printed as JSON]

EVALUATOR FEEDBACK:
- Overall confidence: 0.72
- Pass: false
- Scores: {...}
- Findings: [...full findings list...]
- Rewrite instructions: ...

Produce a new plan.md and plan.json matching the schema:
[INLINE THE plan.json SCHEMA FROM references/schema.md]

Address every critical and high-severity finding. If all findings are already resolved, return the plan unchanged (this signals the loop can stop via soft pass).
```

### no_progress detection

Compare the new plan's content (summarized by its `summary` field and step descriptions) against the previous iteration. If they are semantically identical or near-identical, mark the iteration as `no_progress`. Apply soft-pass criteria on that iteration's evaluation: if soft pass is met, accept it; otherwise stop and surface the best iteration so far (highest confidence with no critical findings).

### History format for the refiner

When passing prior iterations to the refiner, format history as follows:

```
PRIOR ITERATIONS (do not reintroduce findings already resolved here):
- Iteration 1: confidence=0.72, scores={'completeness': 3, 'feasibility': 4, 'correctness': 3, 'edge_cases': 2, 'dependencies': 4, 'clarity': 4}, passed=False.
    Findings: Missing rollback for failed exports | No mention of error handling
- Iteration 2: confidence=0.88, scores=..., passed=False.
    Findings: ...
```

### Starting from an existing draft (/adversary mode)

If the user provides a plan draft instead of a feature request:
1. Set `phase = "evaluate"` and iteration 1.
2. Save the user's draft as `iteration-1/generator/plan.md` (and a minimal `plan.json`).
3. Go directly to Phase 2 (Evaluate).

---

## CLI Parameters

```bash
adversary-loop [-h] [--task TASK] [--ask ASK] [--constraint CONSTRAINT] [--context-file CONTEXT_FILE] [--max-iterations MAX_ITERATIONS] [--start-phase {generate,evaluate}] [--output-dir OUTPUT_DIR]
```

* `--task`: The adversarial task plugin to load (dynamically loaded from `scripts/tasks/`). Default: `plan_refiner`.
* `--ask`: The feature request or implementation goal. Required on first run.
* `--constraint`: Hard constraint boundaries. Can be passed multiple times. Constraints are now passed to the evaluator and refiner too, so the adversary can flag constraint violations as critical findings.
* `--context-file`: Relevant codebases or files to load into generator context. Can be passed multiple times. These are also surfaced to the evaluator and refiner.
* `--max-iterations`: The maximum iteration budget (default: `5`).
* `--start-phase`: Initial phase. `generate` (default) for `/refine`; `evaluate` for `/adversary` to audit a pre-seeded `iteration-1/generator/` draft without regenerating it.
* `--output-dir`: Output directory for iteration states (default: `.`).

> **Serial execution only.** `loop_state.json` and `context.jsonl` are not concurrency-safe. Do not run two loop invocations against the same `--output-dir` at the same time, or state will be corrupted.

---

## How the Loop Works

The main orchestrator (`scripts/loop.py`) operates as a stateful, idempotent state machine:
1. **Generate**: Emits a prompt from the task plugin and waits for generator outputs (`plan.md` and `plan.json`).
2. **Evaluate**: Emits an evaluator prompt passing the generated outputs and waits for `evaluation.json`.
3. **Refine**: Emits a refiner prompt that combines the plan, findings, and rewrite instructions, then waits for the next version.
4. **Cache**: Uses `context.jsonl` to ensure that identical prompts and loop states are replayed from disk instead of calling the LLM again.

### Termination and final-plan selection

- The pass decision is **computed in code** from the evaluator's scores/findings/confidence; the model's self-reported `pass` field is ignored (it is often inflated).
- A **strong pass** requires `overall_confidence >= 0.95`, every score `>= 4`, and no critical findings. (The `0.95` confidence floor and `0.85` soft-pass floor are tunable constants in `scripts/tasks/plan_refiner.py` — `is_strong_pass` / `is_soft_pass` — if you find the loop never reaches a strong pass or passes too easily for your model.)
- If the refiner returns an unchanged plan (no progress), the loop accepts it as a **soft pass** (`overall_confidence >= 0.85`, every score `>= 4`, no critical findings) instead of regressing further; otherwise it stops with `no_progress`.
- When the loop stops without a strong pass (`max_iterations`, `no_progress`), the **best** iteration so far (highest confidence, no critical findings) is surfaced as the final plan — not necessarily the last iteration. The chosen iteration is recorded as `selected_iteration` in `evaluation_log.json`.
- For the adversarial audit to be honest, run the evaluator as a **separate context** (ideally a different model) that has never seen the generator prompt. A shared context biases the evaluator toward the plan it just watched being written.

---

## Adding New Tasks

You can add new adversarial workflows (e.g. `code_reviewer`) by creating a new Python file in `scripts/tasks/` that inherits from `AdversarialTask` (`scripts/tasks/base_task.py`). The orchestrator automatically discovers and dynamically imports any tasks in this folder, listing them in the command-line help description.

A task must implement: `expected_generator_outputs`, `expected_evaluator_outputs`, `get_generator_prompt`, `get_evaluator_prompt`, `get_refiner_prompt`, `is_strong_pass`, `is_soft_pass`, and `required_evaluation_fields`. The pass decision is computed in code from the evaluator's scores/findings/confidence — do not rely on a self-reported `pass` field. See `scripts/tasks/plan_refiner.py` for a reference implementation.

---

## License

MIT — feel free to use, fork, and improve.
