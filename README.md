# own-codex — Autonomous Local AI Coding Agent

An autonomous, self-healing AI coding agent built from scratch in Python and powered by **Ollama** (`qwen2.5-coder:14b`) — with **zero high-level agent frameworks** (no LangChain, LlamaIndex, or CrewAI).

---

## Architecture

```mermaid
flowchart TD
    A["User Task (CLI / Interactive)"] --> B["Planner (agent/planner.py)"]
    B --> C["Web Research (agent/researcher.py)"]
    C --> D["Episodic Vector Memory (agent/memory.py)"]
    D --> E["Code Generator (Ollama Streaming)"]
    E --> F{"Mode?"}
    F -->|Quick Script| G["AST Security Scan (agent/sandbox.py)"]
    G --> H["Auto Pip Install (agent/dependency_manager.py)"]
    H --> I["Isolated Temp Sandbox Execution"]
    I -->|Error / Timeout| E
    I -->|Success| J["Save generated.py + Memory"]
    F -->|Full Project| K["Clean & Validate Files (agent/validator.py)"]
    K --> L["AST Scan + Build/Test Verify (agent/project_verifier.py)"]
    L -->|Critical Issue / Build Fail| E
    L -->|Pass| M["Write Project + Memory"]
```

---

## Key Features

- **Custom Agentic Loop**: Built-in Plan → Research → Recall → Generate → Validate → Execute → Self-Heal pipeline (`MAX_RETRIES = 5` for scripts, `3` for multi-file projects).
- **Semantic Episodic Memory (`agent/memory.py`)**: Uses Ollama embeddings (`nomic-embed-text`) with pure-Python cosine similarity to recall past successes and failures, with automatic fallback to keyword-overlap scoring when offline.
- **AST Security Guardrails & Sandbox (`agent/sandbox.py`)**: Static `ast.NodeVisitor` blocks dangerous imports (`subprocess`, `shutil`, `ctypes`, etc.) and calls (`eval`, `exec`, `os.system`, etc.) before running code in an isolated temp directory with timeout and output caps.
- **Full Project Build & Test Verification (`agent/project_verifier.py`)**: Verifies Python projects (AST syntax + `pytest`) and Node/React projects (`npm install && npm run build`) in an isolated temp directory so multi-file projects self-heal too.
- **Auto Dependency Resolution (`agent/dependency_manager.py`)**: AST-parses imports, filters Python stdlib, maps package aliases (`cv2` → `opencv-python`, `bs4` → `beautifulsoup4`), and auto-installs missing packages.
- **CLI + `.env` Configuration (`agent/config.py`, `main.py`)**: Supports both interactive mode and headless CLI flags (`--mode`, `--task`, `--model`, `--no-stream`, `--no-verify`).
- **Evaluation Harness (`evals/run_eval.py`)**: 15-task benchmark measuring Pass@1, Pass@N (self-healed), average retries, security catches, and latency.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Language** | Python 3.12 |
| **Local LLM** | Ollama (`qwen2.5-coder:14b` for code, `nomic-embed-text` for embeddings) |
| **Web Research** | `requests` + `beautifulsoup4` (DuckDuckGo HTML search) |
| **Security & Analysis** | Python `ast`, `subprocess`, `tempfile` |
| **Testing & Evals** | `pytest`, `unittest.mock`, custom eval harness |

---

## Quickstart

### 1. Prerequisites
- Python 3.10+
- [Ollama](https://ollama.com/) installed and running:
  ```bash
  ollama pull qwen2.5-coder:14b
  ollama pull nomic-embed-text
  ollama serve
  ```

### 2. Install Dependencies
```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 3. Run the Agent

**Interactive Mode:**
```bash
python main.py
```

**Headless CLI Mode:**
```bash
# Quick single-file Python script
python main.py --mode quick --task "create a CLI calculator with error handling"

# Full multi-file project
python main.py --mode project --task "build a Flask REST API with pytest tests" --project-name flask_api

# View past tasks from memory
python main.py --mode history
```

---

## Testing & Benchmarks

```bash
# Run unit & integration tests
pytest -v

# Run offline mocked benchmark (15 tasks, tests self-healing & security)
python -m evals.run_eval --mode mock

# Run live benchmark against Ollama
python -m evals.run_eval --mode live --max-retries 5
```

---

## Project Structure

```text
own-codex/
├── main.py                     # CLI & interactive agent entrypoint
├── agent/
│   ├── config.py               # .env + environment configuration loader
│   ├── planner.py              # Step-by-step task planning prompt
│   ├── researcher.py           # DuckDuckGo web search & HTML extraction
│   ├── memory.py               # Semantic vector memory + keyword fallback
│   ├── executor.py             # Single-file code generation prompt
│   ├── sandbox.py              # AST security scanner & isolated runner
│   ├── dependency_manager.py   # AST import detection & auto pip install
│   ├── validator.py            # CSS/JS/HTML/JSON cleaners & validators
│   ├── project_manager.py      # Multi-file marker parser & safe writer
│   ├── project_verifier.py     # Python/Node build & test verification
│   └── logger.py               # Timestamped agent.log writer
├── evals/
│   ├── tasks.json              # 15-task coding benchmark suite
│   └── run_eval.py             # Pass@1 / Pass@N benchmark runner
├── tests/                      # Pytest unit & integration tests
├── .env.example                # Sample environment configuration
└── requirements.txt            # Minimal runtime dependencies
```
