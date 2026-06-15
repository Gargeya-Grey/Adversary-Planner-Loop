"""Main orchestration loop for the adversary plan refiner.

This script is stateful and idempotent. It does not call any LLM itself. Each
invocation performs one unit of work (generates a prompt, validates outputs,
requests the next action) and then stops with clear instructions for the
invoking agent.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import importlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cache import (
    append_cache,
    find_cached_output,
    get_output_dir,
    make_cache_key,
    make_input_digest,
    load_context_files,
    robust_json_loads,
)
from tasks.base_task import AdversarialTask

STATE_FILE = "loop_state.json"

def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()

def list_available_tasks() -> list[str]:
    tasks_dir = Path(__file__).parent / "tasks"
    tasks = []
    if tasks_dir.exists():
        for p in tasks_dir.glob("*.py"):
            if p.stem not in ("__init__", "base_task"):
                tasks.append(p.stem)
    return sorted(tasks)

def get_task_instance(task_name: str) -> AdversarialTask:
    if not task_name.isidentifier():
        raise ValueError(f"Invalid task name: {task_name}")
    try:
        module = importlib.import_module(f"tasks.{task_name}")
    except ImportError as e:
        available = list_available_tasks()
        raise ValueError(f"Unknown task: '{task_name}'. Available tasks are: {', '.join(available)}. (Import error: {e})")
    
    for name in dir(module):
        obj = getattr(module, name)
        if isinstance(obj, type) and issubclass(obj, AdversarialTask) and obj is not AdversarialTask:
            return obj()
    
    raise ValueError(f"No class implementing AdversarialTask found in tasks.{task_name}")

def read_state(output_dir: Path) -> dict[str, Any]:
    path = output_dir / STATE_FILE
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"phase": "generate", "iteration": 1, "iterations": []}

def write_state(output_dir: Path, state: dict[str, Any]) -> None:
    (output_dir / STATE_FILE).write_text(json.dumps(state, indent=2), encoding="utf-8")

def print_action_required(prompt_path: Path, expected_outputs: list[str], output_dir: Path) -> None:
    print("\n" + "=" * 70)
    print("AGENT ACTION REQUIRED")
    print("=" * 70)
    print(f"Read the prompt in: {prompt_path}")
    print("Call your LLM with that prompt, then write the following files:")
    for name in expected_outputs:
        print(f"  {output_dir / name}")
    print("Then re-run this script to continue.")
    print("=" * 70 + "\n")

def build_history(iterations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "iteration": it["iteration"],
            "plan_digest": it["plan_digest"],
            "evaluation": it["evaluation"],
            "passed": it["passed"],
        }
        for it in iterations
    ]

def _read_outputs(dir_path: Path, expected_files: list[str]) -> dict[str, str]:
    outputs = {}
    for name in expected_files:
        p = dir_path / name
        if p.exists():
            outputs[name] = p.read_text(encoding="utf-8")
    return outputs

def main(args: argparse.Namespace) -> None:
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    cache_path = output_dir / "context.jsonl"

    state = read_state(output_dir)
    if "ask" not in state:
        state["task"] = args.task
        state["ask"] = args.ask
        state["constraints"] = args.constraint
        state["context_files"] = args.context_file
        state["max_iterations"] = args.max_iterations
        write_state(output_dir, state)

    task_name = state.get("task", "plan_refiner")
    task = get_task_instance(task_name)
    iteration: int = state.get("iteration", 1)
    iterations: list[dict[str, Any]] = state.get("iterations", [])
    phase: str = state.get("phase", "generate")

    if iteration > state.get("max_iterations", 5) and phase != "done":
        print(f"Iteration budget ({state.get('max_iterations', 5)}) exceeded. Stopping.")
        phase = "done"
        state["phase"] = phase
        state["stopped_reason"] = "max_iterations"
        write_state(output_dir, state)

    if phase == "done":
        _finish(output_dir, state, task)
        return

    history = build_history(iterations)
    cache_key = make_cache_key(
        state.get("ask", ""),
        state.get("constraints", []),
        state.get("context_files", []),
        history
    )

    if phase == "refine":
        _refine_phase(args, output_dir, state, cache_key, task)
        return

    if phase == "generate":
        gen_dir = get_output_dir(output_dir, iteration, "generator")
        
        context = load_context_files(state.get("context_files", []))
        prompt = task.get_generator_prompt(state.get("ask", ""), state.get("constraints", []), context)
        
        prompt_path = gen_dir / "prompt.txt"
        prompt_path.write_text(prompt, encoding="utf-8")
        
        input_digest = make_input_digest("generator", prompt)
        cached = find_cached_output(cache_path, cache_key, input_digest)

        if cached:
            cached_dir = Path(cached["output_file"]).parent
            if all((cached_dir / name).exists() for name in task.expected_generator_outputs()):
                print(f"Cache hit for generator (iteration {iteration}). Reusing outputs.")
                state["phase"] = "evaluate"
                state["plan_dir"] = str(cached_dir)
                write_state(output_dir, state)
                print("Re-run this script to continue with evaluation.")
                return

        append_cache(cache_path, cache_key, iteration, "generator", input_digest, gen_dir)
        print_action_required(prompt_path, task.expected_generator_outputs(), gen_dir)
        state["phase"] = "evaluate"
        state["plan_dir"] = str(gen_dir)
        write_state(output_dir, state)
        return

    if phase == "evaluate":
        plan_dir = Path(state["plan_dir"])
        expected_gen = task.expected_generator_outputs()
        if not all((plan_dir / name).exists() for name in expected_gen):
            print(f"Waiting for outputs in {plan_dir}. Please run the LLM and write the files, then re-run this script.")
            return

        eval_dir = get_output_dir(output_dir, iteration, "evaluator")
        
        generated_outputs = _read_outputs(plan_dir, expected_gen)
        prompt = task.get_evaluator_prompt(state.get("ask", ""), generated_outputs)
        
        prompt_path = eval_dir / "prompt.txt"
        prompt_path.write_text(prompt, encoding="utf-8")
        
        input_digest = make_input_digest("evaluator", prompt)
        cached = find_cached_output(cache_path, cache_key, input_digest)

        if cached:
            cached_dir = Path(cached["output_file"]).parent
            if all((cached_dir / name).exists() for name in task.expected_evaluator_outputs()):
                print(f"Cache hit for evaluator (iteration {iteration}). Reusing output.")
                evaluation_path = cached_dir / task.expected_evaluator_outputs()[0]
                evaluation = robust_json_loads(evaluation_path.read_text(encoding="utf-8"))
                _record_evaluation(output_dir, state, task, plan_dir, evaluation)
                return

        append_cache(cache_path, cache_key, iteration, "evaluator", input_digest, eval_dir)
        print_action_required(prompt_path, task.expected_evaluator_outputs(), eval_dir)
        state["phase"] = "record_evaluation"
        state["eval_dir"] = str(eval_dir)
        write_state(output_dir, state)
        return

    if phase == "record_evaluation":
        eval_dir = Path(state["eval_dir"])
        expected_eval = task.expected_evaluator_outputs()
        if not all((eval_dir / name).exists() for name in expected_eval):
            print(f"Waiting for evaluation outputs in {eval_dir}. Please write it and re-run this script.")
            return

        plan_dir = Path(state["plan_dir"])
        evaluation_path = eval_dir / expected_eval[0]
        try:
            evaluation = robust_json_loads(evaluation_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print("Evaluator produced invalid JSON. Treating as failed evaluation.")
            evaluation = {"pass": False, "overall_confidence": 0, "findings": [{"severity": "critical", "description": "Invalid JSON"}], "scores": {}}

        _record_evaluation(output_dir, state, task, plan_dir, evaluation)
        return


def _record_evaluation(output_dir: Path, state: dict[str, Any], task: AdversarialTask, plan_dir: Path, evaluation: dict[str, Any]) -> None:
    iteration: int = state["iteration"]
    iterations: list[dict[str, Any]] = state["iterations"]
    
    # We digest all generator outputs to check for no-progress
    digest_h = hashlib.sha256()
    for name in sorted(task.expected_generator_outputs()):
        p = plan_dir / name
        if p.exists():
            digest_h.update(p.read_bytes())
    plan_digest = digest_h.hexdigest()

    passed = task.is_strong_pass(evaluation)

    iterations.append({
        "iteration": iteration,
        "plan_digest": plan_digest,
        "evaluation": evaluation,
        "passed": passed,
    })

    print(f"Overall confidence: {evaluation.get('overall_confidence')}")
    print(f"Scores: {evaluation.get('scores')}")
    print(f"Strong pass: {passed}")

    if passed:
        state["phase"] = "done"
        state["stopped_reason"] = "pass"
        state["iterations"] = iterations
        write_state(output_dir, state)
        _finish(output_dir, state, task)
        return

    if len(iterations) >= 2 and iterations[-1]["plan_digest"] == iterations[-2]["plan_digest"]:
        state["phase"] = "done"
        state["stopped_reason"] = "no_progress"
        state["iterations"] = iterations
        write_state(output_dir, state)
        _finish(output_dir, state, task)
        return

    state["phase"] = "refine"
    state["iterations"] = iterations
    state["prior_plan_dir"] = str(plan_dir)
    write_state(output_dir, state)
    print(f"Iteration {iteration} did not pass. Re-run this script to generate the refined plan.")


def _refine_phase(args: argparse.Namespace, output_dir: Path, state: dict[str, Any], cache_key: str, task: AdversarialTask) -> None:
    iteration: int = state["iteration"]
    prior_plan_dir = Path(state["prior_plan_dir"])
    eval_dir = output_dir / f"iteration-{iteration}" / "evaluator"
    ref_dir = get_output_dir(output_dir, iteration + 1, "refiner")
    cache_path = output_dir / "context.jsonl"

    generated_outputs = _read_outputs(prior_plan_dir, task.expected_generator_outputs())
    
    evaluation = {}
    if state.get("iterations"):
        evaluation = state["iterations"][-1].get("evaluation", {})

    prompt = task.get_refiner_prompt(state["ask"], generated_outputs, evaluation)
    
    prompt_path = ref_dir / "prompt.txt"
    prompt_path.write_text(prompt, encoding="utf-8")

    input_digest = make_input_digest("refiner", prompt)
    cached = find_cached_output(cache_path, cache_key, input_digest)

    if cached:
        cached_dir = Path(cached["output_file"]).parent
        if all((cached_dir / name).exists() for name in task.expected_generator_outputs()):
            print(f"Cache hit for refiner (iteration {iteration + 1}). Reusing outputs.")
            state["iteration"] = iteration + 1
            state["phase"] = "evaluate"
            state["plan_dir"] = str(cached_dir)
            write_state(output_dir, state)
            print("Re-run this script to continue with evaluation.")
            return

    append_cache(cache_path, cache_key, iteration + 1, "refiner", input_digest, ref_dir)
    print_action_required(prompt_path, task.expected_generator_outputs(), ref_dir)
    state["iteration"] = iteration + 1
    state["phase"] = "evaluate"
    state["plan_dir"] = str(ref_dir)
    write_state(output_dir, state)


def _finish(output_dir: Path, state: dict[str, Any], task: AdversarialTask) -> None:
    iterations: list[dict[str, Any]] = state.get("iterations", [])
    if not iterations:
        print("No iterations completed yet.")
        return

    final_iter = iterations[-1]
    final_plan_dir = output_dir / f"iteration-{final_iter['iteration']}"
    
    final_plan_role_dir = final_plan_dir / "generator"
    for role in ("refiner", "generator"):
        candidate = final_plan_dir / role / task.expected_generator_outputs()[0]
        if candidate.exists():
            final_plan_role_dir = final_plan_dir / role
            break

    # Copy all outputs to top level
    for name in task.expected_generator_outputs():
        src = final_plan_role_dir / name
        dst = output_dir / name
        if src.exists():
            dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

    evaluation_log = {
        "task": state.get("task"),
        "ask": state.get("ask"),
        "max_iterations": state.get("max_iterations"),
        "iterations": iterations,
        "final_plan": str(output_dir / task.expected_generator_outputs()[0]) if task.expected_generator_outputs() else "",
        "final_passed": final_iter.get("passed", False),
        "stopped_reason": state.get("stopped_reason"),
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    (output_dir / "evaluation_log.json").write_text(json.dumps(evaluation_log, indent=2), encoding="utf-8")

    print("\n=== Loop finished ===")
    print(f"Stopped reason: {state.get('stopped_reason')}")
    print(f"Evaluation log: {output_dir / 'evaluation_log.json'}")
    print(f"Cache: {output_dir / 'context.jsonl'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    available_tasks = list_available_tasks()
    parser.add_argument(
        "--task",
        default="plan_refiner",
        help=f"Which adversarial task to run. Available tasks: {', '.join(available_tasks)}"
    )
    parser.add_argument("--ask", required=False, help="The user's implementation request. Required on first run.")
    parser.add_argument("--constraint", action="append", default=[], help="Hard constraints.")
    parser.add_argument("--context-file", action="append", default=[], help="Paths to context files.")
    parser.add_argument("--max-iterations", type=int, default=5)
    parser.add_argument("--output-dir", default=".", help="Workspace directory.")
    args = parser.parse_args()

    output_dir = Path(args.output_dir).resolve()
    if not (output_dir / STATE_FILE).exists() and not args.ask:
        parser.error("--ask is required for the first run.")

    main(args)
