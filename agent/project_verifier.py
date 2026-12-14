"""
Project Verifier — Build and test verification for multi-file generated projects.

Runs real compilation, test, or build checks in an isolated temporary directory
before saving a generated project, enabling Full Project Mode to self-heal.
"""

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile


def _materialize_temp_project(files, target_dir):
    """Write a filename -> content dict safely into target_dir."""
    for filename, content in files.items():
        norm = os.path.normpath(filename)
        if os.path.isabs(norm) or norm.startswith(".."):
            continue
        dest = os.path.join(target_dir, norm)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w", encoding="utf-8") as f:
            f.write(content)


def _verify_python_files(files, project_dir, timeout=60):
    """Verify Python files via AST syntax check and pytest (if tests exist)."""
    py_files = [f for f in files if f.endswith(".py")]
    if not py_files:
        return True, "No Python files to verify.", False

    # 1. Syntax check every Python file
    for fname in py_files:
        try:
            ast.parse(files[fname], filename=fname)
        except SyntaxError as e:
            return False, f"Python syntax error in {fname} (line {e.lineno}): {e.msg}", False

    # 2. Run pytest if test files are present
    has_tests = any(
        os.path.basename(f).startswith("test_") or "/tests/" in f.replace("\\", "/")
        for f in py_files
    )
    if has_tests:
        try:
            res = subprocess.run(
                [sys.executable, "-m", "pytest", "-q"],
                cwd=project_dir,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            if res.returncode != 0:
                output = (res.stdout + "\n" + res.stderr).strip()
                return False, f"Pytest failed:\n{output[:1500]}", False
            return True, f"Python syntax + pytest passed ({len(py_files)} files).", False
        except subprocess.TimeoutExpired:
            return False, f"Pytest timed out after {timeout}s.", False
        except Exception as e:
            return False, f"Pytest execution error: {e}", False

    return True, f"Python syntax check passed ({len(py_files)} files).", False


def _verify_node_project(files, project_dir, timeout=180):
    """Verify Node/React project via `npm install` and `npm run build`."""
    if "package.json" not in files:
        return True, "No package.json found.", False

    try:
        pkg = json.loads(files["package.json"])
    except json.JSONDecodeError as e:
        return False, f"Invalid package.json: {e}", False

    npm_bin = shutil.which("npm")
    if not npm_bin:
        return True, "Skipped Node build verification (npm not installed).", True

    try:
        install_res = subprocess.run(
            [npm_bin, "install", "--no-audit", "--no-fund"],
            cwd=project_dir,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if install_res.returncode != 0:
            err = (install_res.stderr or install_res.stdout).strip()
            return False, f"npm install failed:\n{err[:1500]}", False

        scripts = pkg.get("scripts", {})
        if "build" in scripts:
            build_res = subprocess.run(
                [npm_bin, "run", "build"],
                cwd=project_dir,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            if build_res.returncode != 0:
                err = (build_res.stderr or build_res.stdout).strip()
                return False, f"npm run build failed:\n{err[:1500]}", False
            return True, "npm install && npm run build passed.", False

        return True, "npm install passed (no build script defined).", False
    except subprocess.TimeoutExpired:
        return False, f"Node build verification timed out after {timeout}s.", False
    except Exception as e:
        return False, f"Node verification error: {e}", False


def verify_project(files, timeout=120):
    """
    Verify a generated multi-file project in an isolated temporary directory.

    Supports Python projects (AST syntax + pytest) and Node/React projects
    (npm install + npm run build when npm is available).

    Returns:
        (success: bool, report: str, skipped: bool)
    """
    if not files:
        return False, "No files to verify.", False

    temp_dir = tempfile.mkdtemp(prefix="codex_proj_verify_")
    try:
        _materialize_temp_project(files, temp_dir)
        reports = []
        skipped_any = False

        if any(f.endswith(".py") for f in files):
            py_ok, py_msg, py_skip = _verify_python_files(files, temp_dir, timeout=timeout)
            reports.append(py_msg)
            skipped_any = skipped_any or py_skip
            if not py_ok:
                return False, "\n".join(reports), False

        if "package.json" in files:
            node_ok, node_msg, node_skip = _verify_node_project(files, temp_dir, timeout=timeout)
            reports.append(node_msg)
            skipped_any = skipped_any or node_skip
            if not node_ok:
                return False, "\n".join(reports), False

        if not reports:
            return True, "No verifiable Python or Node build targets detected.", True

        return True, "\n".join(reports), skipped_any
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
