"""Approved prompt variations for the project dashboard's agents."""

from contextlib import contextmanager
from contextvars import ContextVar

OPTIONS = {
    "code_analysis": {
        "default": "Analyze the repository",
        "maintenance": "Focus on maintainability and identify specific files that need attention.",
    },
    "test_generation": {
        "default": "Generate regression tests",
        "boundary": "Prioritize edge cases and error handling for the behaviors identified in the supplied context.",
    },
    "debug": {
        "default": "Diagnose failing tests",
        "minimal_fix": "Prefer the smallest fix that addresses the recorded failure.",
    },
    "review": {
        "default": "Review code",
        "correctness": "Focus on correctness and concrete failure cases.",
    },
    "documentation": {
        "default": "Document the project",
        "usage": "Focus on entry points and examples for users of the project.",
    },
    "devops": {
        "default": "Review CI configuration",
        "ci": "Focus on build and test stages of continuous integration.",
    },
    "quality": {"default": "Assess the quality gate"},
}
_focus = ContextVar("agent_prompt_focus", default="")


@contextmanager
def selected_prompt(agent, option):
    token = _focus.set(OPTIONS[agent][option] if agent and option != "default" else "")
    try:
        yield
    finally:
        _focus.reset(token)


def apply_focus(prompt):
    focus = _focus.get()
    return f"{prompt}\n\nRequested focus: {focus}" if focus else prompt
