"""
own-codex — Your Personal AI Coding Agent

An autonomous code generation agent powered by Ollama (local LLM).
Takes a natural-language task and:
  1. Plans the implementation
  2. Researches online
  3. Recalls past experience (semantic vector memory + keyword fallback)
  4. Generates code (with streaming output)
  5. Scans for security issues (AST-based)
  6. Auto-installs dependencies
  7. Executes/verifies in an isolated sandbox
  8. Self-heals on failure

Supports two modes:
  - Quick Script: single-file Python generation & execution
  - Full Project: multi-file project with validation & build verification
"""

import argparse
import json
import re
import time
import requests

from agent.config import AgentConfig
from agent.planner import create_plan
from agent.researcher import search_docs
from agent.memory import save_memory, recall_memory
from agent.logger import log
from agent.executor import build_prompt
from agent.sandbox import scan_code, run_sandboxed
from agent.dependency_manager import auto_install_dependencies
from agent.validator import validate_project_files, clean_all_files
from agent.project_manager import (
    get_multifile_prompt,
    parse_multifile_response,
    create_project,
)
from agent.project_verifier import verify_project

# ── Configuration ────────────────────────────────────────────────────────────

DEFAULT_CONFIG = AgentConfig.from_env()
OLLAMA_URL = DEFAULT_CONFIG.ollama_generate_url
MODEL = DEFAULT_CONFIG.model
MAX_RETRIES = DEFAULT_CONFIG.max_retries
EXECUTION_TIMEOUT = DEFAULT_CONFIG.execution_timeout


# ── LLM Communication ───────────────────────────────────────────────────────

def call_llm(prompt, stream_output=True, config=None):
    """
    Call Ollama LLM with streaming support for real-time token output.

    Args:
        prompt: The prompt to send
        stream_output: If True, print tokens in real-time
        config: Optional AgentConfig instance

    Returns:
        Complete response string
    """
    cfg = config or DEFAULT_CONFIG
    try:
        res = requests.post(
            cfg.ollama_generate_url,
            json={
                "model": cfg.model,
                "prompt": prompt,
                "stream": True,
            },
            stream=True,
            timeout=cfg.llm_timeout,
        )
        res.raise_for_status()

        full_response = ""
        for line in res.iter_lines():
            if line:
                try:
                    data = json.loads(line)
                    token = data.get("response", "")
                    full_response += token
                    if stream_output:
                        print(token, end="", flush=True)
                except json.JSONDecodeError:
                    continue

        if stream_output:
            print()
        return full_response

    except requests.exceptions.ConnectionError:
        print("\n❌ Cannot connect to Ollama. Is it running? (ollama serve)")
        return ""
    except requests.exceptions.Timeout:
        print("\n❌ Ollama request timed out.")
        return ""
    except Exception as e:
        print(f"\n❌ LLM Error: {e}")
        return ""


# ── Code Utilities ───────────────────────────────────────────────────────────

def clean_code(code):
    """Extract Python code from markdown fences and strip surrounding prose."""
    fenced_blocks = re.findall(
        r"```(?:python|py)?\s*\n([\s\S]*?)```",
        code,
        flags=re.IGNORECASE,
    )
    if fenced_blocks:
        # Pick the longest fenced block (handles prose before/after code)
        return max(fenced_blocks, key=len).strip()

    lines = code.split("\n")
    cleaned = [line for line in lines if not line.strip().startswith("```")]
    return "\n".join(cleaned).strip()


# ── Agent Modes ──────────────────────────────────────────────────────────────

def run_quick_script(task, config=None):
    """
    Quick Script Mode — Generate and execute a single Python file.

    Pipeline: Plan → Research → Recall → Generate → Scan → Install Deps → Execute
    """
    cfg = config or DEFAULT_CONFIG
    log("New Task (Quick Script): " + task)

    # Step 1: Create plan
    print("\n🧠 Creating plan...")
    plan = call_llm(create_plan(task), stream_output=False, config=cfg)
    print(plan)

    # Step 2: Research
    print("\n🌐 Researching...")
    research = search_docs(task)
    print(research[:500] + "..." if len(research) > 500 else research)

    # Step 3: Recall past experience
    print("\n📚 Checking memory...")
    memory_context = recall_memory(
        task,
        embed_model=cfg.embed_model,
        embed_url=cfg.ollama_embeddings_url,
    )
    if memory_context:
        print(memory_context[:300] + "...")
    else:
        print("No relevant past experience found.")

    # Step 4: Build prompt
    prompt = build_prompt(task, plan, research, memory_context)

    # Retry loop
    for i in range(cfg.max_retries):
        print(f"\n{'='*50}")
        print(f"🚀 Attempt {i + 1}/{cfg.max_retries}")
        print(f"{'='*50}")

        # Generate code
        print("\n💻 Generating code...")
        raw_code = call_llm(prompt, stream_output=cfg.stream, config=cfg)
        code = clean_code(raw_code)

        if not code:
            print("⚠️ Empty response from LLM, retrying...")
            time.sleep(2)
            continue

        # Security scan
        print("\n🔒 Security scan...")
        is_safe, scan_msg = scan_code(code)
        print(f"   {scan_msg}")

        if not is_safe:
            log("Security violation: " + scan_msg)
            print("⚠️ Regenerating safer code...")

            prompt = f"""
The previous code had security issues:
{scan_msg}

Original task: {task}

Rewrite the code WITHOUT using any dangerous operations.
Avoid: subprocess, os.system, shutil, eval, exec, __import__

STRICT RULES:
- Output ONLY raw Python code
- NO markdown
- NO explanation

Return safe, working code only.
"""
            time.sleep(1)
            continue

        # Auto-install dependencies
        print("\n📦 Checking dependencies...")
        deps_ok, dep_msgs = auto_install_dependencies(code)

        if not deps_ok:
            print("⚠️ Some dependencies failed to install.")
            log("Dependency install failure: " + "; ".join(dep_msgs))

        # Execute in sandbox
        print("\n▶️ Executing in sandbox...")
        success, out, err = run_sandboxed(code, timeout=cfg.execution_timeout)

        if success:
            print("\n" + "=" * 50)
            print("✅ SUCCESS! Output:")
            print("=" * 50)
            print(out if out else "(no output)")

            with open("generated.py", "w", encoding="utf-8") as f:
                f.write(code)

            save_memory(
                {
                    "task": task,
                    "plan": plan,
                    "code": code,
                    "success": True,
                },
                embed_model=cfg.embed_model,
                embed_url=cfg.ollama_embeddings_url,
            )
            log("Success")
            return True

        # Failed — prepare fix prompt
        print(f"\n❌ ERROR:\n{err}")
        log("Error: " + err[:500])

        save_memory(
            {
                "task": task,
                "plan": plan,
                "code": code,
                "error": err[:500],
                "success": False,
            },
            embed_model=cfg.embed_model,
            embed_url=cfg.ollama_embeddings_url,
        )

        prompt = f"""
Fix this Python code.

ERROR:
{err}

CODE:
{code}

STRICT RULES:
- Output ONLY raw Python code
- NO markdown
- NO explanation
- Fix the error while keeping functionality
- Include all necessary imports

Return fixed code only.
"""
        time.sleep(1)

    print(f"\n❌ Failed after {cfg.max_retries} retries.")
    log("Failed after all retries")
    return False


def run_full_project(task, project_name=None, config=None, interactive=True):
    """
    Full Project Mode — Generate a multi-file project.

    Pipeline: Plan → Research → Recall → Generate Multi-File
              → Clean → Validate → Security Scan → Build/Test Verify
              → Retry if needed → Create Project
    """
    cfg = config or DEFAULT_CONFIG
    log("New Task (Full Project): " + task)

    # Step 1: Create plan
    print("\n🧠 Creating plan...")
    plan = call_llm(create_plan(task), stream_output=False, config=cfg)
    print(plan)

    # Step 2: Research
    print("\n🌐 Researching...")
    research = search_docs(task)
    print(research[:500] + "..." if len(research) > 500 else research)

    # Step 3: Recall past experience
    print("\n📚 Checking memory...")
    memory_context = recall_memory(
        task,
        embed_model=cfg.embed_model,
        embed_url=cfg.ollama_embeddings_url,
    )
    if memory_context:
        print(memory_context[:300] + "...")
    else:
        print("No relevant past experience found.")

    # Step 4: Build multi-file prompt
    prompt = get_multifile_prompt(task, plan, research, memory_context)

    max_project_retries = cfg.max_project_retries
    files = {}

    for attempt in range(max_project_retries):
        print(f"\n{'='*50}")
        print(f"📁 Project Generation — Attempt {attempt + 1}/{max_project_retries}")
        print(f"{'='*50}")

        # Generate
        print("\n💻 Generating project files...")
        raw_response = call_llm(prompt, stream_output=cfg.stream, config=cfg)

        # Parse into files
        files = parse_multifile_response(raw_response)

        if not files:
            print("\n⚠️ Could not parse project files from LLM response.")
            if attempt < max_project_retries - 1:
                print("Retrying with stronger instructions...")
                prompt = f"""
Your previous response could not be parsed into project files.

You MUST use this exact format for EVERY file:

### FILE: filename.ext ###
<file content>

Original task: {task}

Generate the project again. Use ### FILE: markers for EVERY file.
NO explanations outside files. ONLY code inside files.
"""
                time.sleep(2)
                continue
            else:
                print("Falling back to single-file mode...")
                return run_quick_script(task, config=cfg)

        print(f"\n📁 Parsed {len(files)} files: {', '.join(files.keys())}")

        # Step 5: Smart cleaning (removes LLM text leaks)
        print("\n🧹 Cleaning generated files...")
        files = clean_all_files(files)

        # Step 6: Validate all files
        print("\n🔍 Validating project quality...")
        is_valid, issues = validate_project_files(files)

        if issues:
            for severity, msg in issues:
                icon = "🔴" if severity == "critical" else "🟡"
                print(f"   {icon} [{severity.upper()}] {msg}")

        # Step 7: Security scan Python files
        print("\n🔒 Security scanning...")
        all_safe = True
        security_errors = []
        for fname, content in files.items():
            if fname.endswith(".py"):
                is_safe, msg = scan_code(content)
                status = "✅" if is_safe else "🚫"
                print(f"   {status} {fname}: {msg}")
                if not is_safe:
                    all_safe = False
                    security_errors.append(f"{fname}: {msg}")

        if not all_safe:
            print("⚠️ Some Python files have security issues.")

        # Step 8: Real build / syntax / test verification
        verify_ok = True
        verify_report = ""
        if cfg.verify_projects:
            print("\n🧪 Verifying build & tests in isolated temp directory...")
            verify_ok, verify_report, skipped = verify_project(files)
            icon = "⏭️" if skipped else ("✅" if verify_ok else "❌")
            print(f"   {icon} {verify_report}")

        # Retry if critical static issues, security failures, or build/test failures
        needs_retry = (not is_valid) or (not all_safe) or (not verify_ok)
        if needs_retry and attempt < max_project_retries - 1:
            print(f"\n🔄 Issues found, regenerating (attempt {attempt + 2})...")

            critical_issues = [msg for sev, msg in issues if sev == "critical"]
            all_failures = critical_issues + security_errors
            if not verify_ok and verify_report:
                all_failures.append(f"Build/Test Verification Failed:\n{verify_report}")

            prompt = f"""
Your previous code had CRITICAL issues that must be fixed:

ISSUES FOUND:
{chr(10).join('- ' + issue for issue in all_failures)}

Original task: {task}

IMPORTANT REMINDERS:
- .css files must contain ONLY valid CSS — no English text or descriptions
- .json files must contain ONLY valid JSON — no comments
- .js files must contain ONLY valid JavaScript
- .py files must pass syntax & security checks without dangerous imports
- Use ### FILE: marker format for each file

Regenerate the ENTIRE project with these issues fixed.
"""
            time.sleep(2)
            continue

        break

    # Resolve project name
    if project_name is None:
        if interactive:
            project_name = input("Enter project name (or press Enter for auto): ").strip()
        else:
            project_name = ""
    if not project_name:
        project_name = task[:30].replace(" ", "_")

    success, path, msg = create_project(project_name, files)
    print(f"\n{msg}")

    if success:
        save_memory(
            {
                "task": task,
                "plan": plan,
                "files": list(files.keys()),
                "project_path": path,
                "success": True,
            },
            embed_model=cfg.embed_model,
            embed_url=cfg.ollama_embeddings_url,
        )
        log(f"Project created: {path}")
    else:
        log(f"Project creation failed: {msg}")

    return success


# ── CLI & Main Entry Point ───────────────────────────────────────────────────

def parse_args(argv=None):
    """Parse command-line arguments for headless or interactive execution."""
    parser = argparse.ArgumentParser(
        prog="own-codex",
        description="own-codex — Autonomous Local AI Coding Agent (Ollama)",
    )
    parser.add_argument(
        "--mode",
        choices=["interactive", "quick", "project", "history"],
        default="interactive",
        help="Execution mode (default: interactive)",
    )
    parser.add_argument(
        "--task",
        type=str,
        default="",
        help="Task or project description for non-interactive runs",
    )
    parser.add_argument(
        "--project-name",
        type=str,
        default=None,
        help="Optional output directory name for --mode project",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Override Ollama model (e.g., qwen2.5-coder:14b)",
    )
    parser.add_argument(
        "--ollama-url",
        type=str,
        default=None,
        help="Override Ollama base URL (e.g., http://localhost:11434)",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=None,
        help="Override max self-healing retries",
    )
    parser.add_argument(
        "--no-stream",
        action="store_true",
        help="Disable real-time token streaming",
    )
    parser.add_argument(
        "--no-verify",
        action="store_true",
        help="Skip build/test verification in project mode",
    )
    return parser.parse_args(argv)


def build_config_from_args(args):
    """Build an AgentConfig merging .env/defaults with CLI overrides."""
    cfg = AgentConfig.from_env()
    if args.model:
        cfg.model = args.model
    if args.ollama_url:
        cfg.ollama_base_url = args.ollama_url
    if args.max_retries is not None:
        cfg.max_retries = args.max_retries
    if args.no_stream:
        cfg.stream = False
    if args.no_verify:
        cfg.verify_projects = False
    return cfg


def agent(config=None):
    """Main interactive agent interface with mode selection."""
    cfg = config or DEFAULT_CONFIG
    print(f"""
╔══════════════════════════════════════════════════╗
║              🧠 own-codex Agent                  ║
║       Your Personal AI Coding Assistant          ║
║                                                  ║
║  Model: {cfg.model:<40} ║
╚══════════════════════════════════════════════════╝
    """)

    while True:
        print("\n📋 Choose mode:")
        print("  1. ⚡ Quick Script (single Python file)")
        print("  2. 📁 Full Project (multi-file with structure)")
        print("  3. 📚 View Past Tasks")
        print("  4. 🚪 Exit")

        choice = input("\nYour choice (1-4): ").strip()

        if choice == "1":
            task = input("\n🎯 Enter your task: ").strip()
            if task:
                run_quick_script(task, config=cfg)
            else:
                print("⚠️ Task cannot be empty.")

        elif choice == "2":
            task = input("\n🎯 Enter your project description: ").strip()
            if task:
                run_full_project(task, config=cfg, interactive=True)
            else:
                print("⚠️ Description cannot be empty.")

        elif choice == "3":
            memory_ctx = recall_memory("", max_results=10)
            if memory_ctx:
                print(f"\n{memory_ctx}")
            else:
                print("\n📭 No past tasks found.")

        elif choice == "4":
            print("\n👋 Goodbye!")
            break

        else:
            print("❌ Invalid choice. Enter 1-4.")


def main(argv=None):
    """CLI entrypoint dispatching to interactive or headless modes."""
    args = parse_args(argv)
    cfg = build_config_from_args(args)

    if args.mode == "history":
        memory_ctx = recall_memory("", max_results=10)
        print(memory_ctx if memory_ctx else "📭 No past tasks found.")
        return 0

    if args.mode == "quick":
        if not args.task.strip():
            print("❌ --task is required for --mode quick")
            return 1
        ok = run_quick_script(args.task.strip(), config=cfg)
        return 0 if ok else 1

    if args.mode == "project":
        if not args.task.strip():
            print("❌ --task is required for --mode project")
            return 1
        ok = run_full_project(
            args.task.strip(),
            project_name=args.project_name,
            config=cfg,
            interactive=False,
        )
        return 0 if ok else 1

    agent(config=cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
