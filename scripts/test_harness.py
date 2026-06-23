import sys
import tempfile
import json
from pathlib import Path

# Add scripts directory to path to allow direct imports
sys.path.append(str(Path(__file__).parent))

from cache import robust_json_loads, read_cache
from loop import get_task_instance, list_available_tasks
from tasks.plan_refiner import PlanRefinerTask


def test_robust_json_loads():
    print("Testing robust_json_loads...")
    
    # 1. Normal JSON
    assert robust_json_loads('{"a": 1, "b": "hello"}') == {"a": 1, "b": "hello"}
    
    # 2. Markdown wrapped JSON
    markdown_wrapped = """```json
{
  "a": 1,
  "b": "hello"
}
```"""
    assert robust_json_loads(markdown_wrapped) == {"a": 1, "b": "hello"}
    
    # 3. Code fence with no label
    code_fence_no_label = """```
{"a": 1}
```"""
    assert robust_json_loads(code_fence_no_label) == {"a": 1}
    
    # 4. Leading and trailing text
    leading_trailing = """Here is your output:
{
  "a": 1
}
I hope this is correct."""
    assert robust_json_loads(leading_trailing) == {"a": 1}
    
    # 5. Invalid JSON should raise json.JSONDecodeError
    try:
        robust_json_loads('{"a": 1')
        assert False, "Should have raised JSONDecodeError"
    except json.JSONDecodeError:
        pass
        
    print("robust_json_loads tests passed!")


def test_read_cache_resilience():
    print("Testing read_cache resilience against corruption...")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        cache_path = Path(tmpdir) / "test_cache.jsonl"
        
        # Write 1 valid line, 1 corrupted line, 1 valid line
        valid_1 = {"cache_key": "abc", "iteration": 1, "role": "generator"}
        corrupted = "this is not valid json{}"
        valid_2 = {"cache_key": "def", "iteration": 2, "role": "evaluator"}
        
        with cache_path.open("w", encoding="utf-8") as f:
            f.write(json.dumps(valid_1) + "\n")
            f.write(corrupted + "\n")
            f.write(json.dumps(valid_2) + "\n")
            
        entries = read_cache(cache_path)
        assert len(entries) == 2
        assert entries[0]["cache_key"] == "abc"
        assert entries[1]["cache_key"] == "def"
        
    print("read_cache resilience tests passed!")


def test_get_task_instance():
    print("Testing get_task_instance dynamic loading...")
    
    # 1. Load valid built-in task
    task = get_task_instance("plan_refiner")
    assert isinstance(task, PlanRefinerTask)
    
    # 2. Invalid task name raises ValueError and suggests available tasks
    try:
        get_task_instance("non_existent_task")
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "plan_refiner" in str(e)
        assert "Unknown task" in str(e)
        
    # 3. Unsafe task name raises ValueError due to python identifier check
    try:
        get_task_instance("../../unsafe")
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "Invalid task name" in str(e)
        
    print("get_task_instance tests passed!")


def test_is_strong_pass_defensive():
    print("Testing is_strong_pass defensive validation...")
    task = PlanRefinerTask()
    
    # 1. Perfect pass — note: the model's self-reported `pass` field is now ignored.
    perfect = {
        "pass": False,  # intentionally false; pass is derived from scores/findings/confidence
        "overall_confidence": 0.98,
        "scores": {
            "completeness": 5,
            "feasibility": 5,
            "correctness": 5,
            "edge_cases": 5,
            "dependencies": 5,
            "clarity": 5
        },
        "findings": []
    }
    assert task.is_strong_pass(perfect) is True
    
    # 2. The self-reported pass flag has no effect (derived in code)
    self_reported_pass = perfect.copy()
    self_reported_pass["pass"] = True
    assert task.is_strong_pass(self_reported_pass) is True  # still passes
    self_reported_fail = perfect.copy()
    self_reported_fail["pass"] = False
    assert task.is_strong_pass(self_reported_fail) is True  # still passes
    
    # 3. Failed overall confidence
    failed_confidence = perfect.copy()
    failed_confidence["overall_confidence"] = 0.92
    assert task.is_strong_pass(failed_confidence) is False
    
    # 4. Low scores
    low_scores = perfect.copy()
    low_scores["scores"] = {
        "completeness": 3,
        "feasibility": 5,
        "correctness": 5,
        "edge_cases": 5,
        "dependencies": 5,
        "clarity": 5
    }
    assert task.is_strong_pass(low_scores) is False
    
    # 5. Critical findings
    critical_findings = perfect.copy()
    critical_findings["findings"] = [{"severity": "critical", "description": "Big flaw"}]
    assert task.is_strong_pass(critical_findings) is False
    
    # 6. Malformed types (should return False and not crash)
    malformed_scores = perfect.copy()
    malformed_scores["scores"] = "not a dict"
    assert task.is_strong_pass(malformed_scores) is False
    
    malformed_confidence = perfect.copy()
    malformed_confidence["overall_confidence"] = "not a float"
    assert task.is_strong_pass(malformed_confidence) is False
    
    malformed_eval = "not a dict"
    assert task.is_strong_pass(malformed_eval) is False
    
    print("is_strong_pass defensive tests passed!")


def test_is_soft_pass():
    print("Testing is_soft_pass...")
    task = PlanRefinerTask()

    all_fours = {
        "overall_confidence": 0.88,
        "scores": {
            "completeness": 4, "feasibility": 4, "correctness": 4,
            "edge_cases": 4, "dependencies": 4, "clarity": 4,
        },
        "findings": [{"severity": "high", "description": "minor"}],
    }
    # Below strong-pass (0.88 < 0.95) but meets soft-pass (>= 0.85, no critical, all >= 4)
    assert task.is_strong_pass(all_fours) is False
    assert task.is_soft_pass(all_fours) is True

    # Confidence just under 0.85 -> not a soft pass
    just_under = all_fours.copy()
    just_under["overall_confidence"] = 0.84
    assert task.is_soft_pass(just_under) is False

    # A critical finding blocks the soft pass
    with_critical = all_fours.copy()
    with_critical["findings"] = [{"severity": "critical", "description": "blocker"}]
    assert task.is_soft_pass(with_critical) is False

    # A score under 4 blocks the soft pass
    low_score = all_fours.copy()
    low_score["scores"] = dict(all_fours["scores"], edge_cases=3)
    assert task.is_soft_pass(low_score) is False

    print("is_soft_pass tests passed!")


def test_required_evaluation_fields():
    print("Testing required_evaluation_fields...")
    task = PlanRefinerTask()
    required = task.required_evaluation_fields()
    assert "overall_confidence" in required
    assert "scores" in required
    assert "findings" in required
    print("required_evaluation_fields tests passed!")


def main():
    print("Starting Adversary Framework test suite...")
    try:
        test_robust_json_loads()
        test_read_cache_resilience()
        test_get_task_instance()
        test_is_strong_pass_defensive()
        test_is_soft_pass()
        test_required_evaluation_fields()
        print("\nAll unit tests passed successfully! [Exiting 0]")
        sys.exit(0)
    except AssertionError as e:
        print(f"\nTEST FAILURE: AssertionError - {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\nTEST FAILURE: Unexpected exception: {type(e).__name__} - {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
