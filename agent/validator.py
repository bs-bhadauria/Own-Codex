"""
Output Validator — Post-generation quality checks.

Catches common LLM mistakes like:
- Plain text leaked into CSS/HTML/JS/JSON files
- Invalid JSON structure
- Missing critical project files
- Syntax issues in generated code
"""

import json
import re


def _is_css_selector(line):
    """
    Heuristic: is this line likely a CSS selector vs plain English text?

    CSS selectors are typically short, contain special chars (. # : [ > ~ +),
    and don't have many space-separated words.
    Plain English sentences are long with many words.
    """
    words = line.split()
    # If it has 5+ space-separated words and is long, it's likely English
    if len(words) >= 5 and len(line) > 40:
        return False
    # If it contains CSS selector characters, it's likely a selector
    if any(c in line for c in '.#:[]>~+&'):
        return True
    # Short identifier-like lines (e.g., "body", "div", "h1") are selectors
    if len(words) <= 3 and len(line) < 60:
        return True
    return False


# ── File-Type Validators ─────────────────────────────────────────────────────

def validate_css(content, filename):
    """
    Validate CSS file content for common LLM errors.
    Returns list of (severity, message) tuples.
    """
    issues = []

    lines = content.split("\n")
    in_block = False
    brace_count = 0

    for i, line in enumerate(lines, 1):
        stripped = line.strip()

        # Track brace depth
        brace_count += stripped.count("{") - stripped.count("}")

        # Detect plain text outside CSS blocks (the most common LLM mistake)
        if not in_block and brace_count == 0 and stripped:
            # Skip empty lines, comments, @-rules, selectors
            if (not stripped.startswith("/*") and
                not stripped.startswith("*") and
                not stripped.startswith("//") and
                not stripped.startswith("@") and
                not stripped.endswith("{") and
                not stripped.endswith(",") and
                not stripped.endswith(";") and
                not stripped.endswith("*/") and
                not _is_css_selector(stripped) and
                len(stripped) > 20):  # likely a sentence, not a selector
                issues.append((
                    "critical",
                    f"Line {i}: Plain text found in CSS file — "
                    f"'{stripped[:60]}...'" if len(stripped) > 60 else
                    f"Line {i}: Plain text found in CSS file — '{stripped}'"
                ))

        if "{" in stripped:
            in_block = True
        if brace_count == 0:
            in_block = False

    # Check for unmatched braces
    if brace_count != 0:
        issues.append(("warning", f"Unmatched braces in {filename} (depth: {brace_count})"))

    return issues


def validate_html(content, filename):
    """Validate HTML file for common issues."""
    issues = []

    if "<!DOCTYPE" not in content.upper() and "<html" not in content.lower():
        issues.append(("warning", f"{filename}: Missing <!DOCTYPE html> declaration"))

    if "<div id=\"root\">" not in content and "<div id='root'>" not in content:
        if "react" in content.lower() or "React" in content:
            issues.append(("warning", f"{filename}: Missing <div id='root'> for React mount point"))

    return issues


def validate_json(content, filename):
    """Validate JSON file structure."""
    issues = []

    try:
        parsed = json.loads(content)

        # Package.json specific checks
        if filename == "package.json":
            if "dependencies" not in parsed and "devDependencies" not in parsed:
                issues.append(("warning", f"{filename}: No dependencies defined"))
            if "scripts" not in parsed:
                issues.append(("warning", f"{filename}: No scripts defined"))

    except json.JSONDecodeError as e:
        issues.append(("critical", f"{filename}: Invalid JSON — {e}"))

    return issues


def validate_javascript(content, filename):
    """Validate JS/JSX file for common LLM mistakes."""
    issues = []

    lines = content.split("\n")
    for i, line in enumerate(lines, 1):
        stripped = line.strip()

        # Detect plain English sentences mixed into JS (not in comments or strings)
        if (len(stripped) > 40 and
            not stripped.startswith("//") and
            not stripped.startswith("*") and
            not stripped.startswith("/*") and
            not stripped.startswith("'") and
            not stripped.startswith('"') and
            not stripped.startswith("`") and
            not any(kw in stripped for kw in [
                "import", "export", "const", "let", "var", "function",
                "return", "if", "else", "for", "while", "class",
                "=", "{", "}", "(", ")", "=>", "<", ">", ";",
            ])):
            issues.append((
                "warning",
                f"{filename}:{i}: Possible plain text in JS — '{stripped[:50]}...'"
            ))

    return issues


# ── Master File Cleaner ──────────────────────────────────────────────────────

def clean_file_content(content, filename):
    """
    Smart cleaning of file content based on file type.
    Removes LLM artifacts like markdown fences, trailing explanations, etc.

    Returns cleaned content.
    """
    lines = content.split("\n")
    cleaned_lines = []

    # Remove markdown fences (all file types)
    for line in lines:
        if line.strip().startswith("```"):
            continue
        cleaned_lines.append(line)

    content = "\n".join(cleaned_lines)

    ext = _get_extension(filename)

    if ext == ".css":
        content = _clean_css(content)
    elif ext in (".js", ".jsx", ".ts", ".tsx"):
        content = _clean_js(content)
    elif ext == ".json":
        content = _clean_json(content)

    return content.strip()


def _get_extension(filename):
    """Get file extension in lowercase."""
    if "." in filename:
        return "." + filename.rsplit(".", 1)[-1].lower()
    return ""


def _clean_css(content):
    """Remove non-CSS content from CSS files."""
    lines = content.split("\n")
    cleaned = []
    brace_depth = 0

    for line in lines:
        stripped = line.strip()
        brace_depth += stripped.count("{") - stripped.count("}")

        # Keep: empty lines, comments, CSS rules, selectors, @-rules
        if (not stripped or
            stripped.startswith("/*") or
            stripped.startswith("*") or
            stripped.startswith("*/") or
            stripped.startswith("//") or
            stripped.startswith("@") or
            brace_depth > 0 or
            stripped.endswith("{") or
            stripped.endswith(",") or
            stripped.endswith(";") or
            _is_css_selector(stripped)):
            cleaned.append(line)
        # Skip lines that look like plain English sentences
        elif len(stripped) > 20 and " " in stripped and not any(c in stripped for c in "{}:;"):
            continue
        else:
            cleaned.append(line)

    return "\n".join(cleaned)


def _clean_js(content):
    """Remove trailing non-JS content."""
    # If the file ends with plain text after all code, remove it
    lines = content.split("\n")
    # Find last line with actual JS syntax
    last_code_line = len(lines) - 1
    for i in range(len(lines) - 1, -1, -1):
        stripped = lines[i].strip()
        if (stripped and
            any(c in stripped for c in "{}();=<>/") or
            stripped.startswith("//") or
            stripped.startswith("import") or
            stripped.startswith("export") or
            not stripped):
            last_code_line = i
            break

    return "\n".join(lines[:last_code_line + 1])


def _clean_json(content):
    """Ensure JSON content is valid — extract JSON from surrounding text."""
    content = content.strip()

    # If it's already valid JSON, return as-is
    try:
        json.loads(content)
        return content
    except json.JSONDecodeError:
        pass

    # Try to extract JSON object from surrounding text
    match = re.search(r'\{[\s\S]*\}', content)
    if match:
        try:
            json.loads(match.group())
            return match.group()
        except json.JSONDecodeError:
            pass

    return content


# ── Master Validator ─────────────────────────────────────────────────────────

def validate_project_files(files):
    """
    Validate all files in a generated project.

    Args:
        files: dict of filename -> content

    Returns:
        (all_valid: bool, issues: list of (severity, message))
    """
    all_issues = []

    for filename, content in files.items():
        ext = _get_extension(filename)

        if ext == ".css":
            all_issues.extend(validate_css(content, filename))
        elif ext == ".html":
            all_issues.extend(validate_html(content, filename))
        elif ext == ".json":
            all_issues.extend(validate_json(content, filename))
        elif ext in (".js", ".jsx", ".ts", ".tsx"):
            all_issues.extend(validate_javascript(content, filename))

    has_critical = any(sev == "critical" for sev, _ in all_issues)

    return not has_critical, all_issues


def clean_all_files(files):
    """
    Clean all files in a project dict using smart file-type-aware cleaning.

    Args:
        files: dict of filename -> content

    Returns:
        dict of filename -> cleaned content
    """
    cleaned = {}
    for filename, content in files.items():
        cleaned[filename] = clean_file_content(content, filename)
    return cleaned
