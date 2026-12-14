"""Tests for agent.config and main CLI argument parsing."""

from agent.config import AgentConfig
from main import parse_args, build_config_from_args, clean_code


def test_agent_config_defaults():
    """Verify default AgentConfig properties."""
    cfg = AgentConfig()
    assert cfg.model == "qwen2.5-coder:14b"
    assert cfg.embed_model == "nomic-embed-text"
    assert cfg.ollama_generate_url == "http://localhost:11434/api/generate"
    assert cfg.ollama_embeddings_url == "http://localhost:11434/api/embeddings"


def test_agent_config_from_dotenv(tmp_path, monkeypatch):
    """Verify AgentConfig loads values from a .env file."""
    monkeypatch.delenv("OWN_CODEX_MODEL", raising=False)
    monkeypatch.delenv("OWN_CODEX_MAX_RETRIES", raising=False)
    monkeypatch.delenv("OWN_CODEX_VERIFY_PROJECTS", raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "OWN_CODEX_MODEL=qwen2.5-coder:7b\n"
        "OWN_CODEX_MAX_RETRIES=3\n"
        "OWN_CODEX_VERIFY_PROJECTS=false\n",
        encoding="utf-8",
    )

    cfg = AgentConfig.from_env(dotenv_path=str(env_file))
    assert cfg.model == "qwen2.5-coder:7b"
    assert cfg.max_retries == 3
    assert cfg.verify_projects is False


def test_cli_parse_args_and_overrides(monkeypatch):
    """Verify CLI flags override config values."""
    monkeypatch.delenv("OWN_CODEX_MODEL", raising=False)
    args = parse_args([
        "--mode", "quick",
        "--task", "build a cli timer",
        "--model", "deepseek-coder:6.7b",
        "--max-retries", "2",
        "--no-stream",
        "--no-verify",
    ])
    cfg = build_config_from_args(args)
    assert args.mode == "quick"
    assert args.task == "build a cli timer"
    assert cfg.model == "deepseek-coder:6.7b"
    assert cfg.max_retries == 2
    assert cfg.stream is False
    assert cfg.verify_projects is False


def test_clean_code_extracts_fenced_block_with_prose():
    """Verify clean_code drops surrounding prose when markdown fences exist."""
    raw = (
        "Here is the Python solution:\n\n"
        "```python\n"
        "def add(a, b):\n"
        "    return a + b\n"
        "print(add(2, 3))\n"
        "```\n\n"
        "Hope this helps!"
    )
    cleaned = clean_code(raw)
    assert cleaned == "def add(a, b):\n    return a + b\nprint(add(2, 3))"
