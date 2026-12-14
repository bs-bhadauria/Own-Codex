"""Tests for agent.project_verifier module."""

from agent.project_verifier import verify_project


def test_verify_project_valid_python():
    """Valid Python files should pass syntax verification."""
    files = {
        "app.py": "def add(a, b):\n    return a + b\n",
        "utils.py": "VALUE = 42\n",
    }
    ok, report, skipped = verify_project(files)
    assert ok is True
    assert skipped is False
    assert "passed" in report.lower()


def test_verify_project_python_syntax_error():
    """Python syntax errors should fail verification."""
    files = {
        "app.py": "def broken(:\n    pass\n",
    }
    ok, report, skipped = verify_project(files)
    assert ok is False
    assert "syntax error" in report.lower()


def test_verify_project_python_with_passing_pytest():
    """Python project with passing pytest suite should pass."""
    files = {
        "calc.py": "def mul(a, b):\n    return a * b\n",
        "test_calc.py": "from calc import mul\n\ndef test_mul():\n    assert mul(3, 4) == 12\n",
    }
    ok, report, skipped = verify_project(files)
    assert ok is True
    assert "pytest passed" in report.lower()


def test_verify_project_python_with_failing_pytest():
    """Python project with failing pytest suite should fail."""
    files = {
        "calc.py": "def mul(a, b):\n    return a + b\n",
        "test_calc.py": "from calc import mul\n\ndef test_mul():\n    assert mul(3, 4) == 12\n",
    }
    ok, report, skipped = verify_project(files)
    assert ok is False
    assert "pytest failed" in report.lower()


def test_verify_project_invalid_package_json():
    """Malformed package.json should fail verification."""
    files = {
        "package.json": '{"name": "demo", broken}',
    }
    ok, report, skipped = verify_project(files)
    assert ok is False
    assert "invalid package.json" in report.lower()
