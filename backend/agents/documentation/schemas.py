"""Typed outputs for the documentation agent."""

from pydantic import BaseModel, Field


class ReadmeSection(BaseModel):
    """One proposed README section."""

    title: str
    content: str


class DocstringSuggestion(BaseModel):
    """One proposed docstring or comment improvement."""

    file: str
    symbol: str = ""
    suggestion: str


class DocumentationResult(BaseModel):
    """Structured documentation produced by the documentation agent."""

    readme_sections: list[ReadmeSection] = Field(default_factory=list)
    docstring_suggestions: list[DocstringSuggestion] = Field(default_factory=list)
    api_notes: list[str] = Field(default_factory=list)


def empty_documentation_result() -> DocumentationResult:
    """Return a valid empty result when model output cannot be parsed."""
    return DocumentationResult()
