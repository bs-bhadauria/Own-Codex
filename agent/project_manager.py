"""
Project Manager — Multi-file project generation.

Parses LLM output containing file markers to create
complete project directory structures.
"""

import os
import re


def get_multifile_prompt(task, plan, research, memory_context=""):
    """
    Build a prompt that instructs the LLM to generate a multi-file project.

    The LLM is asked to output files separated by ### FILE: filename ### markers.
    Contains strict rules to prevent common LLM mistakes.
    """
    memory_section = ""
    if memory_context:
        memory_section = f"""
PAST EXPERIENCE:
{memory_context}

Learn from past mistakes. Do NOT repeat errors shown above.
"""

    return f"""
You are a senior software engineer. Generate a COMPLETE, PRODUCTION-READY project.

TASK:
{task}

PLAN:
{plan}

RESEARCH:
{research}
{memory_section}
OUTPUT FORMAT:
Separate each file using this EXACT marker format:

### FILE: path/to/filename.ext ###
<file content here>

Example:
### FILE: src/App.js ###
import React from 'react';
... (actual code)

### FILE: package.json ###
{{ "name": "my-app", ... }}

ABSOLUTE RULES — VIOLATION MEANS FAILURE:
1. EVERY file must contain ONLY valid code for its file type:
   - .css files → ONLY valid CSS (no plain text, no English sentences)
   - .js/.jsx files → ONLY valid JavaScript/JSX
   - .html files → ONLY valid HTML
   - .json files → ONLY valid JSON (no comments, no trailing commas)
   - .py files → ONLY valid Python
2. NO explanations, descriptions, or commentary ANYWHERE — not inside files, not between files
3. NO markdown fences (no ```), NO "Here is the code" text
4. Comments must be in the language's comment syntax ONLY (/* */ for CSS, // for JS, # for Python)

QUALITY RULES — FOLLOW ALL:
1. Use LATEST STABLE versions of all frameworks and libraries
   - React 18+ (use createRoot, not ReactDOM.render)
   - react-scripts 5+ (not 4.x)
   - react-router-dom v6+
   - Node packages from 2024+
2. SECURITY:
   - NEVER hardcode usernames, passwords, or API keys in source code
   - Use environment variables or proper auth patterns
   - Use <form> elements with onSubmit for login forms
   - Always validate and sanitize user input
3. COMPLETENESS:
   - Every component must have FULL styling (not skeleton/placeholder)
   - Login must redirect after success using useNavigate()
   - Include logout functionality if login exists
   - Include ALL necessary project files (favicon, manifest.json, .gitignore, README.md)
   - Forms must use <form> with onSubmit (Enter key must work)
4. DESIGN:
   - Modern, attractive UI with proper color palette (not just grey)
   - Responsive design with media queries for mobile/tablet/desktop
   - Centered layouts with proper spacing
   - Hover effects, transitions, and visual feedback
   - Professional typography
5. UX:
   - Loading states where appropriate
   - Error messages for users (not just console.log)
   - Proper navigation between pages
   - Active states for current page in navbar

Generate the complete project now. Remember: ONLY code inside files, ZERO text outside.
"""


def parse_multifile_response(response):
    """
    Parse LLM response containing ### FILE: filename ### markers.

    Returns:
        dict mapping filename -> file content
    """
    files = {}

    # Split by file markers
    pattern = r'###\s*FILE:\s*(.+?)\s*###\s*\n'
    parts = re.split(pattern, response)

    # parts[0] is text before first marker (usually empty/noise)
    # Then alternating: filename, content, filename, content...
    for i in range(1, len(parts) - 1, 2):
        filename = parts[i].strip()
        content = parts[i + 1].strip()

        # Clean any remaining markdown fences
        content = _clean_code(content)

        if filename and content:
            files[filename] = content

    return files


def _clean_code(code):
    """Remove markdown code fences from generated code."""
    lines = code.split("\n")
    cleaned = [line for line in lines if not line.strip().startswith("```")]
    return "\n".join(cleaned).strip()


def create_project(project_name, files, base_dir="projects"):
    """
    Create a project directory and write all files.

    Args:
        project_name: Name for the project directory
        files: dict of filename -> content
        base_dir: Parent directory for projects

    Returns:
        (success: bool, project_path: str, message: str)
    """
    # Sanitize project name
    safe_name = re.sub(r'[^\w\-]', '_', project_name.lower().strip())
    if not safe_name:
        safe_name = "new_project"

    project_path = os.path.join(base_dir, safe_name)

    try:
        os.makedirs(project_path, exist_ok=True)

        created_files = []
        for filename, content in files.items():
            # Prevent path traversal attacks
            safe_filename = os.path.basename(filename)
            if not safe_filename:
                continue

            # Support subdirectories in filenames (e.g., "src/components/Login.js")
            if "/" in filename:
                subdir = os.path.dirname(filename)
                safe_subdir = os.path.normpath(subdir)
                # Ensure no path traversal
                if safe_subdir.startswith(".."):
                    continue
                full_subdir = os.path.join(project_path, safe_subdir)
                os.makedirs(full_subdir, exist_ok=True)
                filepath = os.path.join(full_subdir, safe_filename)
            else:
                filepath = os.path.join(project_path, safe_filename)

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            created_files.append(filename)

        msg = (
            f"✅ Project '{safe_name}' created at: {project_path}\n"
            f"   Files: {', '.join(created_files)}"
        )
        return True, project_path, msg

    except Exception as e:
        return False, project_path, f"❌ Failed to create project: {e}"
