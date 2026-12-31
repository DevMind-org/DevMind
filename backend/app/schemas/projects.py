"""Project request and response schemas."""

from datetime import datetime
import re
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.security.secrets import has_source_secret
from backend.security.guardrails import find_prompt_injection_signals


class LocalFile(BaseModel):
    """Only relative paths under the chosen directory can enter the sandbox."""

    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=240)
    content: str = Field(max_length=65536)

    @field_validator("path")
    @classmethod
    def valid_path(cls, value: str) -> str:
        blocked = {
            "node_modules",
            "vendor",
            "dist",
            "build",
            "venv",
            "env",
            "__pycache__",
            "coverage",
            "target",
            "site-packages",
        }
        for part in value.split("/"):
            if (
                not part
                or part.startswith((".", "-", " "))
                or part.endswith((".", " "))
                or part.casefold() in blocked
                or not re.fullmatch(r"[\w .()+@-]+", part)
                or re.fullmatch(r"(?i)(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?", part)
            ):
                raise ValueError("Unsafe or excluded folder path")
        if not value.endswith((".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rb", ".php")):
            raise ValueError("Unsupported source file")
        return value

    @model_validator(mode="after")
    def validate_source(self):
        if "\0" in self.content or len(self.content.encode("utf8")) > 65536:
            raise ValueError(f"{self.path} must be UTF-8 text up to 64 KiB")
        if has_source_secret(self.content):
            raise ValueError(f"Remove possible secrets or exclude {self.path}")
        if find_prompt_injection_signals(self.content):
            raise ValueError(f"Suspicious instructions in {self.path}. Check or exclude the file.")
        return self


class ProjectCreate(BaseModel):
    """Project creation payload."""

    name: str = Field(min_length=1, max_length=150)
    repo_url: AnyHttpUrl | None = None
    local_files: list[LocalFile] | None = Field(default=None, min_length=1, max_length=64)

    @model_validator(mode="after")
    def validate_snapshot(self):
        if self.local_files is None:
            return self
        if self.repo_url is not None:
            raise ValueError("Choose either a folder or a GitHub URL")
        seen = {item.path.casefold() for item in self.local_files}
        if len(seen) != len(self.local_files):
            raise ValueError("Duplicate file paths")
        for name in seen:
            pieces = name.split("/")
            if any("/".join(pieces[:i]) in seen for i in range(1, len(pieces))):
                raise ValueError("A file and directory share the same path")
        size = sum(len(item.content.encode("utf8")) for item in self.local_files)
        if size > 262144 or not any(item.content.strip() for item in self.local_files):
            raise ValueError("Choose non-empty source files totalling at most 256 KiB")
        return self


class ProjectResponse(BaseModel):
    """Public project data."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    repo_url: str | None
    created_at: datetime
    local_paths: list[str] | None = None
