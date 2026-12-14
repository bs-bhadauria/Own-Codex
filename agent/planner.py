def create_plan(task):
    """
    Generate a detailed step-by-step plan prompt for the LLM.

    The plan emphasizes completeness, security, modern best practices,
    and production-quality output.
    """
    return f"""
Break this task into a detailed step-by-step implementation plan.

TASK:
{task}

Rules:
- Max 7 steps, each step must be specific and actionable
- Include WHAT to build and HOW to build it
- For web projects: specify modern framework versions, responsive design, proper routing
- For any auth/login: specify secure patterns (no hardcoded credentials, use proper form elements)
- For frontend: specify styling approach, layout structure, responsive breakpoints
- Include a final step for testing and validation
- Each step should produce a concrete deliverable

IMPORTANT:
- Think about COMPLETE functionality (not skeleton/stub code)
- Think about EDGE CASES and ERROR HANDLING
- Think about MODERN BEST PRACTICES (latest stable versions)
- Think about SECURITY (never hardcode secrets, validate input)
- Think about UX (redirects after auth, loading states, feedback)

Return numbered steps only, no explanation.
"""
