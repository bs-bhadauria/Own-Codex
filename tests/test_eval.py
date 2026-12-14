"""Tests for evals.run_eval benchmark harness."""

from evals.run_eval import run_benchmark


def test_mock_benchmark_runs_and_self_heals():
    """Verify mock benchmark executes all 15 tasks and demonstrates self-healing."""
    summary = run_benchmark(mode="mock", max_retries=5, save_results=False)
    assert summary["total_tasks"] == 15
    assert summary["pass_at_n_rate"] == 1.0
    assert summary["pass_at_1_rate"] < summary["pass_at_n_rate"]
    assert summary["security_blocks_caught"] >= 1
