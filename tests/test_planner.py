"""Tests for agent.planner module."""

from agent.planner import create_plan


def test_create_plan_returns_string():
    """Verify create_plan returns a non-empty string prompt."""
    result = create_plan("create a calculator app")
    assert isinstance(result, str)
    assert len(result) > 0


def test_create_plan_contains_task():
    """Verify the generated prompt contains the task description."""
    task = "build a web scraper"
    result = create_plan(task)
    assert task in result


def test_create_plan_has_rules():
    """Verify the prompt includes formatting rules."""
    result = create_plan("any task")
    assert "steps" in result.lower() or "step" in result.lower()
    assert "7" in result  # max 7 steps rule
