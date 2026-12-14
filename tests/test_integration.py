"""
Integration test — full agent pipeline with mocked LLM.

Tests the complete flow: plan → research → recall → generate → scan → execute
without requiring Ollama to be running.
"""

import json
from unittest.mock import patch, MagicMock
from agent.planner import create_plan
from agent.executor import build_prompt
from agent.sandbox import scan_code, run_sandboxed
from agent.dependency_manager import get_third_party_imports


def test_full_pipeline_quick_script():
    """
    Simulate the Quick Script flow end-to-end:
    1. Create plan prompt
    2. Build final prompt
    3. Scan generated code
    4. Execute in sandbox
    """
    # Step 1: Plan
    task = "create a function that calculates fibonacci numbers"
    plan_prompt = create_plan(task)
    assert task in plan_prompt

    # Step 2: Simulate LLM response (plan)
    mock_plan = "1. Define fibonacci function\n2. Handle edge cases\n3. Return result"

    # Step 3: Simulate research
    mock_research = "Fibonacci sequence: each number is sum of two preceding ones"

    # Step 4: Build prompt
    prompt = build_prompt(task, mock_plan, mock_research)
    assert task in prompt
    assert mock_plan in prompt

    # Step 5: Simulate LLM code generation
    generated_code = """
def fibonacci(n):
    if n <= 0:
        return 0
    elif n == 1:
        return 1
    else:
        a, b = 0, 1
        for _ in range(2, n + 1):
            a, b = b, a + b
        return b

# Test
for i in range(10):
    print(f"F({i}) = {fibonacci(i)}")
"""

    # Step 6: Security scan
    is_safe, msg = scan_code(generated_code)
    assert is_safe is True, f"Safe code flagged: {msg}"

    # Step 7: Dependency check
    third_party = get_third_party_imports(generated_code)
    assert len(third_party) == 0  # no third-party deps

    # Step 8: Execute in sandbox
    success, out, err = run_sandboxed(generated_code)
    assert success is True
    assert "F(0) = 0" in out
    assert "F(9) = 34" in out


def test_pipeline_blocks_dangerous_code():
    """Verify dangerous LLM output is caught before execution."""
    dangerous_code = """
import subprocess
subprocess.run(['rm', '-rf', '/'])
"""
    is_safe, msg = scan_code(dangerous_code)
    assert is_safe is False
    assert "subprocess" in msg


def test_pipeline_handles_runtime_error():
    """Verify runtime errors in sandbox are caught gracefully."""
    buggy_code = """
result = 10 / 0
"""
    is_safe, _ = scan_code(buggy_code)
    assert is_safe is True  # no dangerous imports

    success, out, err = run_sandboxed(buggy_code)
    assert success is False
    assert "ZeroDivisionError" in err
