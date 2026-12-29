import ast
import json
import re

from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal


class Source(BaseModel):
    name: str = Field(min_length=1, max_length=256, pattern=r"^[^\r\n]+$")
    content: str = Field(min_length=1, max_length=16000)


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    files: list[Source] = Field(default_factory=list, max_length=8)
    url: str = Field(default="", max_length=2048)
    language: Literal["python", "javascript", "java"] = "python"
    framework: str = Field(default="pytest", max_length=80)

    @model_validator(mode="after")
    def limits(self):
        if bool(self.url) == bool(self.files):
            raise ValueError("Supply source files or one public GitHub repository URL")
        if sum(len(f.content) for f in self.files) > 32000:
            raise ValueError("Project exceeds 32000 characters")
        return self


def candidates(source):
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    used = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    return sorted(
        {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in node.names
            if (alias.asname or alias.name.split(".")[0]) not in used
        }
    )


def prepare(submission):
    files = submission["files"]
    focal = files[0]
    code = focal["content"]
    names = [f["name"] for f in files]
    deps = candidates(code) if submission["language"] == "python" else []
    alert = submission["alert"]
    if not alert and "debug=True" in code:
        alert = "Debug mode is enabled in the submitted source."
    route = re.search(
        r"(?m)^.*(?:@\w+\.(?:get|post|put|delete|patch)\(|@(?:Get|Post|Put|Delete)Mapping|\w+\.(?:get|post|put|delete|patch)\().*$",
        code,
        re.I,
    )
    context = "\n\n".join(f"# {f['name']}\n{f['content']}" for f in files)
    return dict(
        language=submission["language"],
        framework=submission["framework"],
        source_file=focal["name"],
        focal_code=code,
        context_pack=json.dumps(
            {
                "files": names,
                "language": submission["language"],
                "excerpts": {f["name"]: f["content"][:3000] for f in files},
            }
        ),
        candidates=json.dumps({"dependencies": deps, "files": names}),
        alert=alert,
        route_code=code[route.start() :][:3000] if route else "",
        context=context,
        traceback=submission["traceback"],
        existing_tests=submission["existing_tests"],
    )
