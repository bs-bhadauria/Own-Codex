def build_prompt(task, plan, research, memory_context=""):
    """
    Build the final structured prompt for code generation.

    Combines the task description, step-by-step plan, web research,
    and any relevant past memory context into a single prompt with
    strict output rules.
    """
    memory_section = ""
    if memory_context:
        memory_section = f"""
PAST EXPERIENCE:
{memory_context}

Use the above past experience to avoid repeating mistakes and leverage successful patterns.
"""

    return f"""
TASK:
{task}

PLAN:
{plan}

RESEARCH:
{research}
{memory_section}
STRICT RULES:
- Output ONLY raw Python code
- NO markdown (no ```python)
- NO explanation
- NO extra text
- Include all necessary imports
- Handle errors gracefully
- Add proper comments in code

Write full working Python code only.
"""
