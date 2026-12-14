"""
Configuration loader for own-codex.

Loads settings from environment variables and an optional `.env` file
without requiring external dependencies.
"""

from dataclasses import dataclass
import os


def load_dotenv(dotenv_path=".env"):
    """Load key=value pairs from a .env file into os.environ if not already set."""
    if not os.path.exists(dotenv_path):
        return
    try:
        with open(dotenv_path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except OSError:
        pass


def _env_int(name, default):
    val = os.getenv(name)
    if val is None:
        return default
    try:
        return int(val)
    except ValueError:
        return default


def _env_bool(name, default):
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


@dataclass
class AgentConfig:
    """Runtime configuration for the own-codex agent."""

    ollama_base_url: str = "http://localhost:11434"
    model: str = "qwen2.5-coder:14b"
    embed_model: str = "nomic-embed-text"
    max_retries: int = 5
    max_project_retries: int = 3
    execution_timeout: int = 30
    llm_timeout: int = 300
    verify_projects: bool = True
    stream: bool = True

    @property
    def ollama_generate_url(self):
        return f"{self.ollama_base_url.rstrip('/')}/api/generate"

    @property
    def ollama_embeddings_url(self):
        return f"{self.ollama_base_url.rstrip('/')}/api/embeddings"

    @classmethod
    def from_env(cls, dotenv_path=".env"):
        """Create an AgentConfig from .env and environment variables."""
        load_dotenv(dotenv_path)
        return cls(
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            model=os.getenv("OWN_CODEX_MODEL", "qwen2.5-coder:14b"),
            embed_model=os.getenv("OWN_CODEX_EMBED_MODEL", "nomic-embed-text"),
            max_retries=_env_int("OWN_CODEX_MAX_RETRIES", 5),
            max_project_retries=_env_int("OWN_CODEX_MAX_PROJECT_RETRIES", 3),
            execution_timeout=_env_int("OWN_CODEX_EXECUTION_TIMEOUT", 30),
            llm_timeout=_env_int("OWN_CODEX_LLM_TIMEOUT", 300),
            verify_projects=_env_bool("OWN_CODEX_VERIFY_PROJECTS", True),
            stream=_env_bool("OWN_CODEX_STREAM", True),
        )
