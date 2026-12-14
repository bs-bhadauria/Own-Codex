"""Tests for agent.sandbox module."""

from agent.sandbox import scan_code, run_sandboxed


# ── Security Scanner Tests ───────────────────────────────────────────────────

def test_scan_safe_code():
    """Verify safe code passes the scan."""
    code = """
import math
x = math.sqrt(16)
print(x)
"""
    is_safe, msg = scan_code(code)
    assert is_safe is True


def test_scan_blocks_subprocess():
    """Verify importing subprocess is blocked."""
    code = "import subprocess\nsubprocess.run(['ls'])"
    is_safe, msg = scan_code(code)
    assert is_safe is False
    assert "subprocess" in msg


def test_scan_blocks_os_system():
    """Verify os.system() call is blocked."""
    code = "import os\nos.system('rm -rf /')"
    is_safe, msg = scan_code(code)
    assert is_safe is False
    assert "os.system" in msg


def test_scan_blocks_eval():
    """Verify eval() is blocked."""
    code = "result = eval('2+2')"
    is_safe, msg = scan_code(code)
    assert is_safe is False
    assert "eval" in msg


def test_scan_blocks_exec():
    """Verify exec() is blocked."""
    code = "exec('print(1)')"
    is_safe, msg = scan_code(code)
    assert is_safe is False
    assert "exec" in msg


def test_scan_blocks_shutil():
    """Verify shutil import is blocked."""
    code = "import shutil\nshutil.rmtree('/tmp/x')"
    is_safe, msg = scan_code(code)
    assert is_safe is False
    assert "shutil" in msg


def test_scan_blocks_ctypes():
    """Verify ctypes import is blocked."""
    code = "import ctypes"
    is_safe, msg = scan_code(code)
    assert is_safe is False
    assert "ctypes" in msg


def test_scan_syntax_error():
    """Verify syntax errors are caught."""
    code = "def foo(:\n    pass"
    is_safe, msg = scan_code(code)
    assert is_safe is False
    assert "Syntax error" in msg


def test_scan_from_import_blocked():
    """Verify 'from subprocess import ...' is blocked."""
    code = "from subprocess import run\nrun(['echo', 'hi'])"
    is_safe, msg = scan_code(code)
    assert is_safe is False
    assert "subprocess" in msg


# ── Sandboxed Execution Tests ────────────────────────────────────────────────

def test_run_sandboxed_success():
    """Verify safe code executes successfully."""
    code = "print('hello from sandbox')"
    success, out, err = run_sandboxed(code)
    assert success is True
    assert "hello from sandbox" in out


def test_run_sandboxed_error():
    """Verify runtime errors are captured."""
    code = "raise ValueError('test error')"
    success, out, err = run_sandboxed(code)
    assert success is False
    assert "ValueError" in err


def test_run_sandboxed_timeout():
    """Verify long-running code is killed."""
    code = "import time\ntime.sleep(100)"
    success, out, err = run_sandboxed(code, timeout=2)
    assert success is False
    assert "timed out" in err.lower()


def test_run_sandboxed_output_limit():
    """Verify output is truncated to max_output_bytes."""
    code = "print('x' * 100000)"
    success, out, err = run_sandboxed(code, max_output_bytes=100)
    assert success is True
    assert len(out) <= 100
