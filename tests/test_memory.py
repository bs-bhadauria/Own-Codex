"""Tests for agent.memory module."""

import json
import os
import tempfile
import pytest

from agent import memory


@pytest.fixture(autouse=True)
def use_temp_memory(tmp_path, monkeypatch):
    """Use a temporary file for memory during tests."""
    temp_file = str(tmp_path / "test_memory.json")
    monkeypatch.setattr(memory, "MEMORY_FILE", temp_file)
    yield temp_file


def test_save_memory_creates_file(use_temp_memory):
    """Verify save_memory creates the memory file."""
    memory.save_memory({"task": "test task", "success": True})
    assert os.path.exists(use_temp_memory)


def test_save_memory_stores_data(use_temp_memory):
    """Verify saved data is correctly stored."""
    memory.save_memory({"task": "build calculator", "success": True})

    with open(use_temp_memory) as f:
        data = json.load(f)

    assert len(data) == 1
    assert data[0]["task"] == "build calculator"
    assert data[0]["success"] is True
    assert "timestamp" in data[0]


def test_save_multiple_entries(use_temp_memory):
    """Verify multiple entries accumulate."""
    memory.save_memory({"task": "task 1", "success": True})
    memory.save_memory({"task": "task 2", "success": False, "error": "some error"})

    with open(use_temp_memory) as f:
        data = json.load(f)

    assert len(data) == 2


def test_recall_memory_empty():
    """Verify recall returns empty string when no memory exists."""
    result = memory.recall_memory("build a game")
    assert result == ""


def test_recall_memory_finds_relevant(use_temp_memory):
    """Verify recall finds tasks with overlapping keywords."""
    memory.save_memory({"task": "build a python calculator", "success": True})
    memory.save_memory({"task": "create a web scraper", "success": True})

    result = memory.recall_memory("python calculator app")
    assert "calculator" in result.lower()


def test_recall_memory_includes_errors(use_temp_memory):
    """Verify recall includes error info from failures."""
    memory.save_memory({
        "task": "build flask app",
        "success": False,
        "error": "ModuleNotFoundError: flask",
    })

    result = memory.recall_memory("flask app")
    assert "FAILED" in result
    assert "ModuleNotFoundError" in result


def test_cosine_similarity():
    """Verify cosine similarity math."""
    assert memory.cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert memory.cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)
    assert memory.cosine_similarity([], []) == 0.0


def test_recall_memory_semantic_embeddings(use_temp_memory, monkeypatch):
    """Verify recall uses cosine similarity when embeddings are available."""
    fake_vectors = {
        "build a fast web server": [1.0, 0.0, 0.0],
        "create a binary search tree": [0.0, 1.0, 0.0],
        "rest api backend service": [0.95, 0.05, 0.0],
    }
    monkeypatch.setattr(memory, "get_embedding", lambda text, **kw: fake_vectors.get(text))

    memory.save_memory({"task": "build a fast web server", "success": True})
    memory.save_memory({"task": "create a binary search tree", "success": True})

    # Query has zero keyword overlap with "build a fast web server",
    # so only semantic embedding similarity can match it.
    result = memory.recall_memory("rest api backend service", max_results=1)
    assert "fast web server" in result


def test_recall_memory_empty_query_returns_recent(use_temp_memory, monkeypatch):
    """Verify empty query returns recent tasks for history view."""
    monkeypatch.setattr(memory, "get_embedding", lambda text, **kw: None)
    memory.save_memory({"task": "first task", "success": True})
    memory.save_memory({"task": "second task", "success": True})

    result = memory.recall_memory("", max_results=5)
    assert "first task" in result
    assert "second task" in result
