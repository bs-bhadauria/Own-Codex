"""Tests for agent.project_manager module."""

import os
import tempfile
from agent.project_manager import parse_multifile_response, create_project


def test_parse_multifile_response_basic():
    """Verify parsing of ### FILE: xxx ### markers."""
    response = """
### FILE: app.py ###
from flask import Flask
app = Flask(__name__)

### FILE: requirements.txt ###
flask
requests
"""
    files = parse_multifile_response(response)
    assert "app.py" in files
    assert "requirements.txt" in files
    assert "Flask" in files["app.py"]
    assert "flask" in files["requirements.txt"]


def test_parse_multifile_response_empty():
    """Verify empty/garbage response returns empty dict."""
    result = parse_multifile_response("just some random text")
    assert result == {}


def test_parse_multifile_response_strips_markdown():
    """Verify markdown fences are stripped from file contents."""
    response = """
### FILE: app.py ###
```python
print("hello")
```
"""
    files = parse_multifile_response(response)
    assert "app.py" in files
    assert "```" not in files["app.py"]
    assert "print" in files["app.py"]


def test_create_project():
    """Verify project directory and files are created."""
    with tempfile.TemporaryDirectory() as tmp:
        files = {
            "main.py": "print('hello')",
            "config.py": "DEBUG = True",
        }
        success, path, msg = create_project("test_proj", files, base_dir=tmp)

        assert success is True
        assert os.path.exists(path)
        assert os.path.exists(os.path.join(path, "main.py"))
        assert os.path.exists(os.path.join(path, "config.py"))


def test_create_project_sanitizes_name():
    """Verify special characters in project name are sanitized."""
    with tempfile.TemporaryDirectory() as tmp:
        files = {"app.py": "print('hi')"}
        success, path, msg = create_project("My Cool Project!!!", files, base_dir=tmp)

        assert success is True
        assert "my_cool_project___" in path


def test_create_project_prevents_path_traversal():
    """Verify path traversal in filenames is blocked."""
    with tempfile.TemporaryDirectory() as tmp:
        files = {
            "../../etc/passwd": "hacked",
            "safe.py": "print('safe')",
        }
        success, path, msg = create_project("traversal_test", files, base_dir=tmp)

        assert success is True
        assert os.path.exists(os.path.join(path, "safe.py"))
        # The traversal file should NOT exist in the project directory
        # (it gets blocked because ".." paths are filtered out)
        traversal_file = os.path.join(path, "..", "..", "etc", "passwd")
        normalized = os.path.normpath(traversal_file)
        # Verify no file was written outside the project directory
        project_files = os.listdir(path)
        assert "passwd" not in project_files
        assert "etc" not in project_files
