"""Tests for agent.executor module."""

from agent.executor import build_prompt


def test_build_prompt_contains_all_sections():
    """Verify prompt includes task, plan, and research."""
    result = build_prompt("make a game", "step 1: do stuff", "game dev docs")
    assert "make a game" in result
    assert "step 1: do stuff" in result
    assert "game dev docs" in result


def test_build_prompt_has_strict_rules():
    """Verify prompt includes output format rules."""
    result = build_prompt("task", "plan", "research")
    assert "ONLY raw Python code" in result
    assert "NO markdown" in result


def test_build_prompt_without_memory():
    """Verify prompt works without memory context."""
    result = build_prompt("task", "plan", "research")
    assert "PAST EXPERIENCE" not in result


def test_build_prompt_with_memory():
    """Verify memory context is included when provided."""
    result = build_prompt("task", "plan", "research", memory_context="past task context")
    assert "PAST EXPERIENCE" in result
    assert "past task context" in result
