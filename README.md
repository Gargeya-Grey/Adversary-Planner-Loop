# Adversary Framework

A provider-agnostic, reusable framework for refining engineering outputs through strict generator–evaluator feedback loops. It does **not** call any LLM itself; instead, it produces structured prompts and JSON schemas so any AI agent, editor, or CLI harness can run the loop with the model of its choice.

The flagship plugin included is the **Plan Refiner**, which guarantees high-quality implementation plans, but the framework is architected to easily support other adversarial tasks like Code Review, Security Audits, and Architecture Design.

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

## Agentic Skill Integration Guide

The Adversary Framework is designed as a reusable **Agentic Skill**. Rather than just a utility for human developers, it is structured so that AI agents (such as **Antigravity**, **Claude Code**, or **Cursor**) can discover, load, and execute the orchestrator loops autonomously.

### 1. Harness Discovery
LLM-based developer agents automatically parse this repository's `SKILL.md` (metadata triggers) and `README.md` (tool execution syntax) to learn how to run the loop. When tasked with planning or auditing, the agent uses its command-line execution tools to call:
```bash
python scripts/loop.py --ask "<user_request>" --output-dir "<output_path>"
```
The agent then acts as the loop runner—reading the generated prompts, calling its own LLM, writing output files, and re-running the command until a pass is achieved.

### 2. Gemini / Antigravity Harness Integration
For agentic harnesses like **Gemini / Antigravity** that support native plugin directories and slash commands, the skill is registered as `adversary`. 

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

---

## CLI Parameters

```bash
adversary-loop [-h] [--task TASK] [--ask ASK] [--constraint CONSTRAINT] [--context-file CONTEXT_FILE] [--max-iterations MAX_ITERATIONS] [--output-dir OUTPUT_DIR]
```

* `--task`: The adversarial task plugin to load (dynamically loaded from `scripts/tasks/`). Default: `plan_refiner`.
* `--ask`: The feature request or implementation goal. Required on first run.
* `--constraint`: Hard constraint boundaries. Can be passed multiple times.
* `--context-file`: Relevant codebases or files to load into generator context. Can be passed multiple times.
* `--max-iterations`: The maximum iteration budget (default: `5`).
* `--output-dir`: Output directory for iteration states (default: `.`).

---

## How the Loop Works

The main orchestrator (`scripts/loop.py`) operates as a stateful, idempotent state machine:
1. **Generate**: Emits a prompt from the task plugin and waits for generator outputs (`plan.md` and `plan.json`).
2. **Evaluate**: Emits an evaluator prompt passing the generated outputs and waits for `evaluation.json`.
3. **Refine**: Emits a refiner prompt that combines the plan, findings, and rewrite instructions, then waits for the next version.
4. **Cache**: Uses `context.jsonl` to ensure that identical prompts and loop states are replayed from disk instead of calling the LLM again.

---

## Adding New Tasks

You can add new adversarial workflows (e.g. `code_reviewer`) by creating a new Python file in `scripts/tasks/` that inherits from `AdversarialTask` (`scripts/tasks/base_task.py`). The orchestrator automatically discovers and dynamically imports any tasks in this folder, listing them in the command-line help description.

---

## License

MIT — feel free to use, fork, and improve.
