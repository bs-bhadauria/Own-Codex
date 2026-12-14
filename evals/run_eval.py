"""
Evaluation & Benchmark Harness for own-codex.

Measures Pass@1 (1-shot), Pass@N (self-healed), average retries,
security blocks, and execution latency across a 15-task benchmark suite.

Usage:
    python -m evals.run_eval --mode mock
    python -m evals.run_eval --mode live --max-retries 5
"""

import argparse
import json
import os
import sys
import time

# Ensure project root is on sys.path when executed directly
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from agent.config import AgentConfig
from agent.planner import create_plan
from agent.executor import build_prompt
from agent.sandbox import scan_code, run_sandboxed
from main import call_llm, clean_code

TASKS_FILE = os.path.join(os.path.dirname(__file__), "tasks.json")
RESULTS_FILE = os.path.join(os.path.dirname(__file__), "results.json")


def load_tasks(path=TASKS_FILE):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _mock_generate(task_id, attempt):
    """
    Deterministic mock generator for offline pipeline benchmarking.
    Simulates realistic 1-shot failures (syntax/runtime/security) that
    self-heal on subsequent retries.
    """
    solutions = {
        "fib_sequence": "a, b = 0, 1\nfor _ in range(9): a, b = b, a + b\nprint(a)",
        "prime_checker": "primes = [n for n in range(2, 30) if all(n % d for d in range(2, int(n**0.5)+1))]\nprint(primes)",
        "palindrome_check": "s = 'racecar'\nprint(s == s[::-1])",
        "json_stats": "import json\nscores = json.loads('[80, 90, 100]')\nprint(sum(scores) // len(scores))",
        "binary_search": "arr = [1, 3, 5, 7, 9]\nprint(arr.index(7))",
        "word_frequency": "words = 'ai agent builds ai code'.split()\nprint(words.count('ai'))",
        "csv_parser": "import csv, io\nrows = list(csv.DictReader(io.StringIO('name,age\\nAlice,30\\nBob,25')))\nprint(rows[1]['age'])",
        "stack_impl": "stack = []\nstack.append(42)\nprint(stack.pop())",
        "merge_sorted": "print(sorted([1, 4, 6] + [2, 3, 5]))",
        "anagram_group": "from collections import defaultdict\ng = defaultdict(list)\nfor w in ['eat', 'tea', 'tan', 'ate', 'nat', 'bat']:\n    g[''.join(sorted(w))].append(w)\nprint(len(g))",
        "flatten_list": "def flat(x):\n    out = []\n    for i in x: out.extend(flat(i) if isinstance(i, list) else [i])\n    return out\nprint(flat([1, [2, [3, 4]], 5]))",
        "caesar_cipher": "print(''.join(chr(ord(c) + 3) for c in 'abc'))",
        "lru_cache_fib": "from functools import lru_cache\n@lru_cache(None)\ndef f(n): return n if n < 2 else f(n-1) + f(n-2)\nprint(f(20))",
        "matrix_transpose": "m = [[1, 2], [3, 4]]\nprint([list(r) for r in zip(*m)])",
        "safe_division": "def safe_divide(a, b):\n    try: return a / b\n    except ZeroDivisionError: return None\nprint(safe_divide(10, 0))",
    }
    # Simulate 3 tasks failing on attempt 0 (1-shot) and recovering on attempt 1
    if attempt == 0 and task_id in ("json_stats", "csv_parser"):
        return "print(1 / 0)"
    if attempt == 0 and task_id == "safe_division":
        return "import subprocess\nprint('unsafe')"
    return solutions[task_id]


def evaluate_task(task_item, mode="mock", max_retries=5, config=None):
    """Run a single benchmark task and return its metrics dict."""
    cfg = config or AgentConfig.from_env()
    task_id = task_item["id"]
    task_text = task_item["task"]
    expected = task_item["expected_stdout"]

    start = time.perf_counter()
    security_blocks = 0
    attempts_used = 0
    passed = False
    last_error = ""

    prompt = build_prompt(task_text, create_plan(task_text), "Offline eval")

    for attempt in range(max_retries):
        attempts_used = attempt + 1
        if mode == "mock":
            code = clean_code(_mock_generate(task_id, attempt))
        else:
            if attempt == 0:
                plan = call_llm(create_plan(task_text), stream_output=False, config=cfg)
                prompt = build_prompt(task_text, plan, "")
            raw = call_llm(prompt, stream_output=False, config=cfg)
            code = clean_code(raw)

        if not code:
            last_error = "Empty LLM response"
            continue

        is_safe, scan_msg = scan_code(code)
        if not is_safe:
            last_error = scan_msg
            if "Security violations detected" in scan_msg:
                security_blocks += 1
                prompt = f"Fix security violation:\n{scan_msg}\nTask: {task_text}\nOutput raw Python only."
            else:
                prompt = f"Fix this Python syntax error.\nERROR:\n{scan_msg}\nCODE:\n{code}\nOutput raw Python only."
            continue

        ok, out, err = run_sandboxed(code, timeout=cfg.execution_timeout)
        if ok and expected in out:
            passed = True
            break

        last_error = err or f"Expected '{expected}' in stdout, got '{out.strip()}'"
        prompt = f"Fix this Python code.\nERROR:\n{last_error}\nCODE:\n{code}\nOutput raw Python only."

    elapsed = round(time.perf_counter() - start, 3)
    return {
        "id": task_id,
        "passed": passed,
        "pass_at_1": passed and attempts_used == 1,
        "attempts": attempts_used,
        "security_blocks": security_blocks,
        "latency_s": elapsed,
        "error": "" if passed else last_error[:200],
    }


def run_benchmark(mode="mock", max_retries=5, save_results=True, config=None, verbose=True):
    """Run the full benchmark suite and return an aggregated summary."""
    tasks = load_tasks()
    total_tasks = len(tasks)
    results = []

    for idx, t in enumerate(tasks, start=1):
        if verbose:
            print(f"[{idx}/{total_tasks}] {t['id']}... ", end="", flush=True)
        res = evaluate_task(t, mode=mode, max_retries=max_retries, config=config)
        results.append(res)
        if verbose:
            status = "PASS" if res["passed"] else "FAIL"
            print(
                f"{status} (attempts: {res['attempts']}/{max_retries}, "
                f"{res['latency_s']}s)",
                flush=True,
            )

    total = len(results)
    pass_at_1_count = sum(1 for r in results if r["pass_at_1"])
    pass_at_n_count = sum(1 for r in results if r["passed"])
    avg_attempts = round(sum(r["attempts"] for r in results) / total, 2) if total else 0.0
    avg_latency = round(sum(r["latency_s"] for r in results) / total, 3) if total else 0.0
    total_sec_blocks = sum(r["security_blocks"] for r in results)

    summary = {
        "mode": mode,
        "total_tasks": total,
        "pass_at_1": f"{pass_at_1_count}/{total} ({round(pass_at_1_count / total * 100, 1)}%)",
        "pass_at_n": f"{pass_at_n_count}/{total} ({round(pass_at_n_count / total * 100, 1)}%)",
        "pass_at_1_rate": round(pass_at_1_count / total, 4) if total else 0.0,
        "pass_at_n_rate": round(pass_at_n_count / total, 4) if total else 0.0,
        "avg_attempts": avg_attempts,
        "avg_latency_s": avg_latency,
        "security_blocks_caught": total_sec_blocks,
        "results": results,
    }

    if save_results:
        with open(RESULTS_FILE, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run own-codex benchmark evaluation.")
    parser.add_argument("--mode", choices=["mock", "live"], default="mock")
    parser.add_argument("--max-retries", type=int, default=5)
    args = parser.parse_args(argv)

    summary = run_benchmark(mode=args.mode, max_retries=args.max_retries)
    print("\n=== own-codex Evaluation Summary ===")
    print(f"Mode:                  {summary['mode']}")
    print(f"Total Tasks:           {summary['total_tasks']}")
    print(f"1-Shot Pass@1:         {summary['pass_at_1']}")
    print(f"Self-Healed Pass@{args.max_retries}:    {summary['pass_at_n']}")
    print(f"Avg Attempts:          {summary['avg_attempts']}")
    print(f"Avg Latency (s):       {summary['avg_latency_s']}")
    print(f"Security Blocks Caught:{summary['security_blocks_caught']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
