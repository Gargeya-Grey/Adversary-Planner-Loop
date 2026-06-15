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

## Agent & LLM Product Integration Guide

Any agent or CLI tool that has access to execute terminal commands can natively leverage this framework. Here is how to trigger and integrate it across different tools:

### 1. Claude Code
Claude Code is a command-line agent. You can ask Claude to run the loop for you directly:
* **How to trigger**:
  ```markdown
  Run the adversary loop to refine this feature: "Build a backup system for our database". Use output directory "./planning_output".
  ```
* **Claude's action**: Claude Code will locate `adversary-loop` (or the script), execute the initialization, call its own model to complete the generated prompt in `prompt.txt`, write `plan.md` and `plan.json`, and continue the loop execution until a pass is achieved.

### 2. Cursor CLI & Cursor Composer
Cursor is a popular AI-first code editor.
* **How to trigger**: Open Cursor Composer (Ctrl+I or Cmd+I) or Cursor Chat and write:
  ```markdown
  Initialize the adversary-loop for "Export CSV from dashboard" in `./csv_run`. Read the prompt and write plan.md / plan.json.
  ```
* **Cursor's action**: Cursor will read the workspace directory, run `python scripts/loop.py`, read the generated `prompt.txt` into its context, generate the plan files directly into the directory, and run the command again to perform the evaluation.

### 3. Warp CLI & Warp AI
Warp is a terminal with built-in AI.
* **How to trigger**: Use Warp's AI Command Search or Agent workflows:
  ```markdown
  Run adversary-loop --task plan_refiner --ask "OAuth2 integration" --output-dir ./oauth_run
  ```
* **Warp's action**: Warp will run the command, present you with the prompt, and let you pipe the LLM response directly into the target files.

### 4. OpenAI Codex / OpenCode / KiloCode
These developer agents generally parse your workspace `README.md` first to discover available tools. By listing this tool in your `README.md`, the agent will automatically discover that it can call:
```bash
python <path-to-repo>/scripts/loop.py --ask "<your_request>" --output-dir "<output_dir>"
```
Whenever they need to write a plan or spec, they will run the command in the background, read the prompt, query their LLM, write the files, and repeat.

### 5. Gemini / Antigravity Harness (Slash Commands)
For harnesses that support native slash commands:

* **/refine `<request>`**
  * **Purpose**: Generate and refine a new implementation plan from scratch.
  * **Flow**: Starts in the `generate` phase. The agent drafts a new plan matching your request, evaluates it, and refines it.
* **/adversary `<plan_draft>`**
  * **Purpose**: Conduct a rigorous, perfectionist peer-review/audit on an existing plan draft.
  * **Flow**: Skips the initial `generate` phase, writes your plan draft directly as the Iteration 1 output, and immediately starts the `evaluate` phase.
  
> [!IMPORTANT]
> **The Autonomous Agent Loop**: Once you trigger `/refine` or `/adversary`, the loop is fully automated in the background. The agent will run the orchestrator script, read the generated prompts, call its internal LLM, write the output files (`plan.md`, `plan.json`, `evaluation.json`), and re-run the script. It repeats this cycle entirely in the background until the evaluator issues a strong-confidence pass. The final perfected plan is then written directly to your workspace.

#### Automated Plugin Installation:
```bash
python scripts/install_plugin.py
```
This automatically registers the `/refine` and `/adversary` slash commands in your local Antigravity plugin directory (`~/.gemini/config/plugins`).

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
