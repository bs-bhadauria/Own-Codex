"""Tests for agent.validator module."""

from agent.validator import (
    validate_css,
    validate_html,
    validate_json,
    validate_javascript,
    validate_project_files,
    clean_file_content,
    clean_all_files,
)


# ── CSS Validator Tests ──────────────────────────────────────────────────────

def test_validate_css_valid():
    """Valid CSS should have no critical issues."""
    css = """
body {
  margin: 0;
  font-family: Arial, sans-serif;
}

.container {
  display: flex;
  justify-content: center;
}
"""
    issues = validate_css(css, "style.css")
    critical = [msg for sev, msg in issues if sev == "critical"]
    assert len(critical) == 0


def test_validate_css_detects_plain_text():
    """Plain English text in CSS should be flagged as critical."""
    css = """
body {
  margin: 0;
}

This project uses modern styling with flexbox and CSS grid for responsive layouts.
"""
    issues = validate_css(css, "index.css")
    critical = [msg for sev, msg in issues if sev == "critical"]
    assert len(critical) > 0
    assert "Plain text" in critical[0]


def test_validate_css_allows_comments():
    """CSS comments should not be flagged."""
    css = """
/* This is a valid CSS comment */
body {
  margin: 0;
}
"""
    issues = validate_css(css, "style.css")
    critical = [msg for sev, msg in issues if sev == "critical"]
    assert len(critical) == 0


# ── HTML Validator Tests ─────────────────────────────────────────────────────

def test_validate_html_valid():
    """Valid HTML should pass."""
    html = '<!DOCTYPE html><html><head></head><body><div id="root"></div></body></html>'
    issues = validate_html(html, "index.html")
    assert len(issues) == 0


# ── JSON Validator Tests ─────────────────────────────────────────────────────

def test_validate_json_valid():
    """Valid JSON should pass."""
    json_str = '{"name": "app", "version": "1.0.0", "dependencies": {}, "scripts": {}}'
    issues = validate_json(json_str, "package.json")
    critical = [msg for sev, msg in issues if sev == "critical"]
    assert len(critical) == 0


def test_validate_json_invalid():
    """Invalid JSON should be flagged as critical."""
    json_str = '{"name": "app", broken}'
    issues = validate_json(json_str, "package.json")
    critical = [msg for sev, msg in issues if sev == "critical"]
    assert len(critical) > 0


def test_validate_json_missing_deps():
    """Package.json without dependencies should warn."""
    json_str = '{"name": "app", "scripts": {}}'
    issues = validate_json(json_str, "package.json")
    warnings = [msg for sev, msg in issues if sev == "warning"]
    assert any("dependencies" in msg for msg in warnings)


# ── JavaScript Validator Tests ───────────────────────────────────────────────

def test_validate_js_valid():
    """Valid JS should have no issues."""
    js = """
import React from 'react';

const App = () => {
  return <div>Hello</div>;
};

export default App;
"""
    issues = validate_javascript(js, "App.js")
    assert len(issues) == 0


# ── File Cleaner Tests ───────────────────────────────────────────────────────

def test_clean_css_removes_plain_text():
    """Smart CSS cleaner should strip plain English text."""
    dirty_css = """
body {
  margin: 0;
  font-family: Arial, sans-serif;
}

This project sets up a React application with modern styling and responsive design patterns.
"""
    cleaned = clean_file_content(dirty_css, "index.css")
    assert "This project sets up" not in cleaned
    assert "body {" in cleaned
    assert "margin: 0" in cleaned


def test_clean_css_keeps_valid_css():
    """CSS cleaner should not remove valid CSS rules."""
    valid_css = """
body {
  margin: 0;
}

.container {
  display: flex;
}
"""
    cleaned = clean_file_content(valid_css, "style.css")
    assert "body {" in cleaned
    assert ".container {" in cleaned
    assert "display: flex" in cleaned


def test_clean_json_extracts_valid():
    """JSON cleaner should extract valid JSON from surrounding text."""
    dirty_json = 'Here is the package.json file:\n{"name": "app", "version": "1.0.0"}\nThis is a valid JSON.'
    cleaned = clean_file_content(dirty_json, "package.json")
    assert cleaned.startswith("{")
    assert '"name"' in cleaned


def test_clean_removes_markdown_fences():
    """Cleaner should strip markdown fences from all file types."""
    dirty = '```javascript\nconsole.log("hello");\n```'
    cleaned = clean_file_content(dirty, "app.js")
    assert "```" not in cleaned
    assert 'console.log("hello")' in cleaned


# ── Master Validator Tests ───────────────────────────────────────────────────

def test_validate_project_valid():
    """A valid project should pass validation."""
    files = {
        "index.html": '<!DOCTYPE html><html><body><div id="root"></div></body></html>',
        "style.css": "body { margin: 0; }",
        "package.json": '{"name": "app", "dependencies": {}, "scripts": {}}',
    }
    is_valid, issues = validate_project_files(files)
    assert is_valid is True


def test_validate_project_with_text_in_css():
    """Project with text in CSS should fail validation."""
    files = {
        "style.css": "body { margin: 0; }\n\nThis is a landing page with modern design.",
    }
    is_valid, issues = validate_project_files(files)
    assert is_valid is False


def test_clean_all_files():
    """clean_all_files should process all files."""
    files = {
        "style.css": "body { margin: 0; }\n\nSome random text explanation here that should be removed.",
        "app.js": '```javascript\nconsole.log("hi");\n```',
    }
    cleaned = clean_all_files(files)
    assert "```" not in cleaned["app.js"]
    assert "Some random text" not in cleaned["style.css"]
