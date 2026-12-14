"""
Episodic Memory for own-codex.

Stores past tasks (successes and failures) in memory.json with optional
semantic vector embeddings (via Ollama) for cosine-similarity retrieval,
falling back gracefully to keyword-overlap scoring when offline.
"""

import datetime
import json
import math
import os
import requests

MEMORY_FILE = "memory.json"
DEFAULT_EMBED_URL = "http://localhost:11434/api/embeddings"
DEFAULT_EMBED_MODEL = "nomic-embed-text"


def _load_all():
    """Load all memory entries from disk."""
    if not os.path.exists(MEMORY_FILE):
        return []
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        print(f"⚠️ Memory load warning: {e}")
        return []


def _save_all(entries):
    """Persist all memory entries to disk."""
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)


def get_embedding(text, model=None, embed_url=None, timeout=5):
    """
    Generate a semantic embedding vector for `text` using Ollama's embeddings API.

    Returns list[float] on success, or None if Ollama / the embedding model
    is unavailable.
    """
    if not text or not text.strip():
        return None

    url = embed_url or os.getenv("OLLAMA_EMBED_URL")
    if not url:
        base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
        url = f"{base}/api/embeddings"
    embed_model = model or os.getenv("OWN_CODEX_EMBED_MODEL", DEFAULT_EMBED_MODEL)

    try:
        res = requests.post(
            url,
            json={"model": embed_model, "prompt": text},
            timeout=timeout,
        )
        res.raise_for_status()
        embedding = res.json().get("embedding")
        if isinstance(embedding, list) and embedding:
            return embedding
    except Exception:
        return None
    return None


def cosine_similarity(vec_a, vec_b):
    """Compute cosine similarity between two equal-length numeric vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0

    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _keyword_score(task, past_task):
    """Compute normalized keyword overlap score in [0.0, 1.0]."""
    task_words = set(task.lower().split())
    past_words = set(past_task.lower().split())
    if not task_words or not past_words:
        return 0.0
    overlap = len(task_words & past_words)
    if overlap == 0:
        return 0.0
    return overlap / max(len(task_words), len(past_words))


def _format_entries(entries):
    """Format recalled memory entries into a readable prompt context string."""
    results = []
    for entry in entries:
        status = "✅ SUCCESS" if entry.get("success") else "❌ FAILED"
        result_text = f"[{status}] Task: {entry.get('task', 'N/A')}"
        if entry.get("error"):
            result_text += f"\n  Error: {entry['error'][:200]}"
        if entry.get("code"):
            result_text += f"\n  Code snippet: {entry['code'][:300]}..."
        elif entry.get("files"):
            result_text += f"\n  Files: {', '.join(entry['files'][:8])}"
        results.append(result_text)

    if not results:
        return ""

    return "PAST RELEVANT TASKS:\n" + "\n\n".join(results)


def save_memory(data, compute_embedding=True, embed_model=None, embed_url=None):
    """
    Save a task result (success or failure) to memory.

    Expected data format:
    {
        "task": "...",
        "plan": "...",
        "success": True/False,
        "code": "...",        # optional
        "error": "...",       # optional (on failure)
    }
    """
    entry = dict(data)
    entry["timestamp"] = str(datetime.datetime.now())

    if compute_embedding and "embedding" not in entry and entry.get("task"):
        embedding = get_embedding(
            entry["task"],
            model=embed_model,
            embed_url=embed_url,
        )
        if embedding is not None:
            entry["embedding"] = embedding

    entries = _load_all()
    entries.append(entry)
    _save_all(entries)


def recall_memory(task, max_results=3, embed_model=None, embed_url=None):
    """
    Search past memories for tasks similar to the current one.

    - If `task` is empty, returns the most recent `max_results` entries.
    - Uses semantic cosine similarity when embeddings are available,
      with automatic fallback to keyword-overlap scoring.
    """
    entries = _load_all()
    if not entries:
        return ""

    if not task or not task.strip():
        recent = list(reversed(entries[-max_results:]))
        return _format_entries(recent)

    query_embedding = get_embedding(task, model=embed_model, embed_url=embed_url)

    scored = []
    for entry in entries:
        past_task = entry.get("task", "")
        entry_embedding = entry.get("embedding")

        if query_embedding is not None and entry_embedding:
            score = cosine_similarity(query_embedding, entry_embedding)
            if score >= 0.3:
                scored.append((score, entry))
        else:
            score = _keyword_score(task, past_task)
            if score > 0.0:
                scored.append((score, entry))

    scored.sort(key=lambda x: x[0], reverse=True)
    top_entries = [entry for _, entry in scored[:max_results]]
    return _format_entries(top_entries)
