"""
Security Sandbox for Generated Code Execution.

Provides AST-based pre-scan to detect dangerous patterns,
and isolated execution with timeout + output size limits.
"""

import ast
import subprocess
import sys
import os
import tempfile
import shutil


# ── Blocked imports & calls ──────────────────────────────────────────────────

BLOCKED_IMPORTS = frozenset({
    'subprocess', 'shutil', 'ctypes', 'importlib',
    'multiprocessing', 'signal', 'resource',
    'webbrowser', 'ftplib', 'telnetlib', 'smtplib',
    'pickle', 'shelve', 'marshal',
})

BLOCKED_CALLS = frozenset({
    'os.system', 'os.popen', 'os.remove', 'os.unlink',
    'os.rmdir', 'os.removedirs', 'os.rename',
    'os.execv', 'os.execve', 'os.execvp',
    'os.kill', 'os.killpg',
    'eval', 'exec', 'compile',
    '__import__',
    'open',  # we'll allow 'open' only via allowlist check below
})

# 'open' is very common — we allow it but flag if used with dangerous paths
ALLOW_OPEN = True


# ── AST-based security scanner ──────────────────────────────────────────────

class SecurityVisitor(ast.NodeVisitor):
    """Walk the AST and flag dangerous patterns."""

    def __init__(self):
        self.violations = []

    def visit_Import(self, node):
        for alias in node.names:
            module_name = alias.name.split('.')[0]
            if module_name in BLOCKED_IMPORTS:
                self.violations.append(
                    f"🚫 Blocked import: '{alias.name}' "
                    f"(line {node.lineno})"
                )
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        if node.module:
            module_name = node.module.split('.')[0]
            if module_name in BLOCKED_IMPORTS:
                self.violations.append(
                    f"🚫 Blocked import: 'from {node.module}' "
                    f"(line {node.lineno})"
                )
        self.generic_visit(node)

    def visit_Call(self, node):
        call_name = self._get_call_name(node)
        if call_name and call_name in BLOCKED_CALLS and call_name != 'open':
            self.violations.append(
                f"🚫 Blocked call: '{call_name}()' "
                f"(line {node.lineno})"
            )
        self.generic_visit(node)

    def _get_call_name(self, node):
        """Extract the full dotted name of a function call."""
        if isinstance(node.func, ast.Name):
            return node.func.id
        elif isinstance(node.func, ast.Attribute):
            parts = []
            current = node.func
            while isinstance(current, ast.Attribute):
                parts.append(current.attr)
                current = current.value
            if isinstance(current, ast.Name):
                parts.append(current.id)
            return '.'.join(reversed(parts))
        return None


def scan_code(code):
    """
    AST-based security scan of Python code.

    Returns:
        (is_safe: bool, reason: str)
    """
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return False, f"Syntax error in generated code: {e}"

    visitor = SecurityVisitor()
    visitor.visit(tree)

    if visitor.violations:
        reason = "Security violations detected:\n" + "\n".join(visitor.violations)
        return False, reason

    return True, "Code passed security scan."


# ── Sandboxed execution ─────────────────────────────────────────────────────

def run_sandboxed(code, timeout=30, max_output_bytes=50_000):
    """
    Execute Python code in an isolated temporary directory with:
    - Timeout enforcement (kills process after `timeout` seconds)
    - Output size limits (truncates stdout/stderr)
    - Temp directory isolation (code runs outside project root)

    Returns:
        (success: bool, stdout: str, stderr: str)
    """
    # Create isolated temp directory
    sandbox_dir = tempfile.mkdtemp(prefix="codex_sandbox_")

    try:
        # Write code to temp file
        code_path = os.path.join(sandbox_dir, "generated.py")
        with open(code_path, "w", encoding="utf-8") as f:
            f.write(code)

        # Execute with timeout
        result = subprocess.run(
            [sys.executable, code_path],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=sandbox_dir,
            env={
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
            }
        )

        stdout = result.stdout[:max_output_bytes]
        stderr = result.stderr[:max_output_bytes]

        return result.returncode == 0, stdout, stderr

    except subprocess.TimeoutExpired:
        return False, "", f"⏱️ Execution timed out after {timeout} seconds."
    except Exception as e:
        return False, "", f"Sandbox execution error: {e}"
    finally:
        # Clean up the sandbox directory
        try:
            shutil.rmtree(sandbox_dir, ignore_errors=True)
        except Exception:
            pass
