"""Bounded reads of public GitHub source. Repository text is never executed."""

import base64
import re
from pathlib import PurePosixPath
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from orchestrator.inputs import Source

SUFFIXES = {"python": ".py", "javascript": ".js", "java": ".java"}


def source_priority(item):
    path = PurePosixPath(item["path"])
    return (
        path.stem == "__init__",
        "tests" in path.parts,
        path.stem.lower() not in {"app", "main", "index", "server"},
        len(path.parts),
        str(path),
    )


async def repository_files(url, language, *, snapshot=False):
    match = re.fullmatch(r"https://github\.com/([\w.-]+)/([\w.-]+)/?", url.strip())
    if not match or any(part in {".", ".."} for part in match.groups()):
        raise HTTPException(422, "Enter a public https://github.com/owner/repository URL")
    owner, repo = match.groups()
    base = f"https://api.github.com/repos/{owner}/{repo.removesuffix('.git')}"
    async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:

        async def get(path):
            response = await client.get(base + path)
            if response.status_code != 200:
                raise HTTPException(
                    422, f"GitHub returned HTTP {response.status_code} for this repository"
                )
            return response.json()

        meta = await get("")
        ref = quote(meta["default_branch"], safe="")
        if snapshot:
            ref = (await get("/commits/" + ref))["sha"]
            if not re.fullmatch("[a-f0-9]{40}", ref):
                raise HTTPException(422, "Invalid commit")
        tree = await get("/git/trees/" + ref + "?recursive=1")
        files = []
        size = 0
        for item in sorted(tree.get("tree", []), key=source_priority):
            path = PurePosixPath(item["path"])
            if (
                item["type"] != "blob"
                or item.get("mode") == "120000"
                or path.is_absolute() or ".." in path.parts or ":" in str(path) or "\\" in str(path)
                or path.suffix != SUFFIXES[language]
                or any(p in {"vendor", "node_modules", ".venv"} for p in path.parts)
                or not 0 < item.get("size", 0) <= 16000
                or len(str(path)) > 256
                or "\n" in str(path)
                or "\r" in str(path)
            ):
                continue
            if size + item["size"] > 32000:
                continue
            blob = await get("/git/blobs/" + quote(item["sha"], safe=""))
            try:
                content = base64.b64decode(blob["content"]).decode("utf-8")
            except UnicodeDecodeError:
                continue
            files.append(Source(name=str(path), content=content))
            size += item["size"]
            if len(files) == 8:
                break
        if not files:
            raise HTTPException(422, "No small UTF-8 source files found for the selected language")
        return (ref, files) if snapshot else files
