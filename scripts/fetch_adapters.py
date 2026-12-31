"""Install only verified DevMind LoRA pairs. No model libraries required."""

import argparse
import hashlib
import http.client
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

import yaml

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "handoff/models.yaml"
CONFIG = "adapter_config.json"
WEIGHTS = "adapter_model.safetensors"
DEFAULT_ARCHIVE_URL = (
    "https://github.com/mohamediliasskaddar/DevMind/releases/download/"
    "adapters-v1.0.0/devmind-adapters-v1.0.0.zip"
)
DEFAULT_ARCHIVE_SHA256 = "1d7515ad7552c4314d901b685c9b3ff49a1d11c92fe34f9398bb57298d1efcd3"
MIB = 1024**2
MAX_ARCHIVE = 4096 * MIB


def check_space(directory: Path, required: int) -> None:
    free = shutil.disk_usage(directory).free
    if required > free:
        raise ValueError(
            f"Not enough disk space in {directory}: need {required / MIB:.1f} MiB, "
            f"have {free / MIB:.1f} MiB. Free space or choose another --model-root."
        )


def verify(directory: Path, spec: dict) -> None:
    """Check the exact parameters used by slm_server.runtime before loading PEFT."""
    for filename in (CONFIG, WEIGHTS):
        file = directory / filename
        if not file.is_file() or file.is_symlink():
            raise ValueError(f"Missing or unsafe file: {file}")
    config = json.loads((directory / CONFIG).read_text(encoding="utf-8"))
    expected = {
        "base_model_name_or_path": spec["base_model"],
        "r": spec["r"],
        "lora_alpha": spec["lora_alpha"],
    }
    if not isinstance(config, dict) or any(config.get(k) != v for k, v in expected.items()):
        raise ValueError(f"Incompatible adapter config: {directory / CONFIG}")
    with (directory / WEIGHTS).open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != spec["sha256"]:
        raise ValueError(f"SHA-256 mismatch: {directory / WEIGHTS} (got {digest})")


def stage_zip(archive: Path, stage: Path, missing: set[str]) -> None:
    """Copy allowlisted files only. Never extract archive-supplied paths."""
    with zipfile.ZipFile(archive) as source:
        selected = {}
        for member in source.infolist():
            path = PurePosixPath(member.filename.replace("\\", "/"))
            if path.name not in (CONFIG, WEIGHTS) or member.is_dir():
                continue
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(f"Unsafe path in {archive.name}: {path}")
            name = path.parent.name
            if path.parent.parts[-2:] == ("devops-adapter-v1", "adapter"):
                name = "devops_v1"
            if name not in missing:  # Skip checkpoints, other versions and installed pairs.
                continue
            if member.file_size > (1 if path.name == CONFIG else 256) * MIB:
                raise ValueError(f"Oversized file in {archive.name}: {path}")
            target = stage / name / path.name
            if target in selected or target.exists():
                raise ValueError(f"Duplicate {name}/{path.name}. Supply one ZIP per version.")
            selected[target] = member
        check_space(stage, sum(member.file_size for member in selected.values()))
        for target, member in selected.items():
            target.parent.mkdir(exist_ok=True)
            with source.open(member) as reader, target.open("xb") as writer:
                shutil.copyfileobj(reader, writer, MIB)


def https_url(url: str) -> urllib.parse.SplitResult:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
        raise ValueError("Provide an HTTPS URL without embedded credentials.")
    return parsed


class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        https_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def authorized_request(url: str, token: str | None, accept: str) -> urllib.request.Request:
    request = urllib.request.Request(url, headers={"Accept": accept})
    if token:
        if not token.isascii() or not token.isprintable() or any(c.isspace() for c in token):
            raise ValueError("Invalid download token. Check whitespace in the token variable.")
        # Signed CDN redirects must never receive the user's provider token.
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    return request


def archive_request(url: str, opener: urllib.request.OpenerDirector) -> urllib.request.Request:
    """Use the Release asset API for private GitHub downloads, ordinary HTTPS otherwise."""
    source = https_url(url)
    binary = "application/octet-stream"
    if source.port in (None, 443) and source.hostname == "huggingface.co":
        return authorized_request(url, os.getenv("HF_TOKEN"), binary)

    match = re.fullmatch(r"/([\w.-]+)/([\w.-]+)/releases/download/([^/]+)/([^/]+)", source.path)
    if url == DEFAULT_ARCHIVE_URL:
        return urllib.request.Request(url)  # Public asset, even on a host with GitHub credentials.
    token = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    if source.hostname != "github.com" or source.port not in (None, 443) or not match or not token:
        return urllib.request.Request(url)

    owner, repo, tag, filename = match.groups()
    api = f"https://api.github.com/repos/{owner}/{repo}/releases"
    metadata = authorized_request(f"{api}/tags/{tag}", token, "application/vnd.github+json")
    with opener.open(metadata, timeout=30) as response:
        release = json.loads(response.read(4 * MIB))
    if not isinstance(release, dict) or not isinstance(release.get("assets"), list):
        raise ValueError("Expected GitHub release metadata. Check the release URL and tag.")
    for asset in release["assets"]:
        if (
            isinstance(asset, dict)
            and asset.get("name") == urllib.parse.unquote(filename)
            and isinstance(asset.get("id"), int)
        ):
            return authorized_request(f"{api}/assets/{asset['id']}", token, binary)
    raise ValueError("GitHub release asset not found. Check the tag, filename and read access.")


def stream_archive(response, partial: Path, offset: int) -> None:
    """Append only to a matching range. A 200 response always replaces stale partial bytes."""
    headers = getattr(response, "headers", {})
    size = int(headers["Content-Length"]) if "Content-Length" in headers else None
    status = getattr(response, "status", 200)
    if status == 206:
        match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", headers.get("Content-Range", ""))
        if not match or int(match[1]) != offset or int(match[2]) + 1 != int(match[3]):
            raise ValueError(f"Unexpected server range. Remove {partial} and try again.")
        if size is not None and offset + size != int(match[3]):
            raise ValueError("Inconsistent response length. Check the ZIP source.")
        size = int(match[3])
    elif status == 200:
        offset = 0
    else:
        raise ValueError(f"Unexpected HTTP status {status}. Check the download URL.")
    if size is not None:
        if size > MAX_ARCHIVE:
            raise ValueError("Archive exceeds 4 GiB")
        available_bytes = partial.stat().st_size if partial.exists() else 0
        check_space(partial.parent, max(0, size - available_bytes))
    total = f" / {size / MIB:.1f} MiB" if size is not None else ""
    action = "Resuming" if offset else "Downloading"
    print(f"{action} at {offset / MIB:.1f} MiB{total}", file=sys.stderr)
    progress = offset
    with partial.open("ab" if offset else "wb") as writer:
        while block := response.read(MIB):
            if writer.tell() + len(block) > MAX_ARCHIVE:
                raise ValueError("Archive exceeds 4 GiB")
            if size is None:
                check_space(partial.parent, len(block))
            writer.write(block)
            if writer.tell() - progress >= 64 * MIB:
                progress = writer.tell()
                print(f"Downloaded {progress / MIB:.1f} MiB{total}", file=sys.stderr)
        if size is not None and writer.tell() != size:
            raise ValueError("Interrupted download. Rerun the same command to resume.")
        print(f"Downloaded {writer.tell() / MIB:.1f} MiB{total}", file=sys.stderr)


def download(url: str, destination: Path, *, cache_dir: Path | None = None) -> None:
    """Retain partial bytes across runs without persisting access tokens or signed URLs."""
    cache = cache_dir or destination.parent
    key = hashlib.sha256(url.encode()).hexdigest()
    partial = cache / f".fetch-{key}.part"
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    if partial.is_symlink() or (
        partial.exists() and (not partial.is_file() or partial.stat().st_nlink != 1)
    ):
        raise ValueError(f"Unsafe download cache file: {partial}")
    offset = partial.stat().st_size if partial.exists() else 0
    opener = urllib.request.build_opener(HTTPSRedirect())
    try:
        request = archive_request(url, opener)
        if offset:
            request.add_header("Range", f"bytes={offset}-")
        try:
            response = opener.open(request, timeout=120)
        except urllib.error.HTTPError as exc:
            if not offset or exc.code != 416:
                raise
            exc.close()
            request.remove_header("Range")
            offset = 0
            response = opener.open(request, timeout=120)
        with response:
            stream_archive(response, partial, offset)
        partial.rename(destination)
    except urllib.error.HTTPError as exc:
        exc.close()
        raise ValueError(
            f"HTTP {exc.code}. Check the ZIP URL, release visibility and read access "
            "(HF_TOKEN for Hugging Face, GH_TOKEN or GITHUB_TOKEN for GitHub)."
        ) from None
    except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError):
        raise ValueError("Network error. Check connectivity and rerun to resume.") from None


def install(root: Path, manifest: dict, archives=(), url: str | None = None) -> None:
    specs = manifest["adapters"]
    if not specs:
        raise ValueError("No adapters in handoff manifest")
    pending = {}
    for name, spec in specs.items():
        directory = root / spec["path"]
        if (
            directory.resolve() != root.resolve() / "adapters" / name
            or Path(name).name != name
            or name in {".", ".."}
        ):
            raise ValueError(f"Unsafe adapter path: {name}")
        if spec["base_model"] != manifest["base_model"]:
            raise ValueError(f"Unexpected base model: {name}")
        if (directory / CONFIG).exists() or (directory / WEIGHTS).exists():
            verify(directory, spec)  # Do not silently repair or replace an existing pair.
        else:
            pending[name] = directory

    if not pending:
        return
    hint = "Missing adapters: " + ", ".join(pending)
    if not archives and not url:
        raise ValueError(hint + ". Supply local ZIPs, --url HTTPS_URL or ADAPTERS_ARCHIVE_URL.")

    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root, prefix=".fetch-") as temp:
        stage = Path(temp)
        for archive in archives:
            stage_zip(archive, stage, set(pending))
        remaining = {name for name in pending if not (stage / name).is_dir()}
        if remaining and url:
            downloaded = stage / "download.zip"
            # Keep incomplete downloads under the Git-ignored adapter tree, outside temp.
            cache = root / "adapters"
            cache.mkdir(exist_ok=True)
            download(url, downloaded, cache_dir=cache)
            if url == DEFAULT_ARCHIVE_URL:
                with downloaded.open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != DEFAULT_ARCHIVE_SHA256:
                        raise ValueError(
                            "Release ZIP SHA-256 mismatch. Check the release before retrying."
                        )
            stage_zip(downloaded, stage, remaining)
        absent = [name for name in pending if not (stage / name).is_dir()]
        if absent:
            raise ValueError("Missing adapters: " + ", ".join(absent) + ". Check ZIP contents.")
        # Validate the entire batch before installing a single file.
        for name in pending:
            verify(stage / name, specs[name])
        for name, directory in pending.items():
            directory.mkdir(parents=True, exist_ok=True)
            for filename in (CONFIG, WEIGHTS):
                # The temporary directory lives under root, on the same filesystem.
                # link() fails atomically if another process already created the file.
                os.link(stage / name / filename, directory / filename)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs="*", type=Path, metavar="ZIP")
    parser.add_argument(
        "--url",
        help="HTTPS ZIP, GitHub Release asset URL or Hugging Face resolve URL. "
        "Overrides ADAPTERS_ARCHIVE_URL. Rerun to resume an interrupted download.",
    )
    parser.add_argument("--verify", action="store_true", help="Never download or install files")
    parser.add_argument(
        "--model-root", type=Path, default=os.getenv("SLM_MODEL_ROOT", ROOT / "models")
    )
    args = parser.parse_args()
    if args.verify and (args.archives or args.url):
        parser.error("--verify cannot be combined with ZIP paths or --url")
    try:
        manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
        url = args.url or os.getenv("ADAPTERS_ARCHIVE_URL")
        if not url and not args.archives:
            url = DEFAULT_ARCHIVE_URL
        if args.verify:
            url = None
        install(args.model_root, manifest, args.archives, url)
    except zipfile.BadZipFile:
        print(
            "Invalid ZIP. Check the archive or use a direct download URL instead of a web page.",
            file=sys.stderr,
        )
        return 1
    except (ValueError, OSError, KeyError, RuntimeError, yaml.YAMLError) as exc:
        print(f"Adapter verification failed: {exc}", file=sys.stderr)
        return 1
    print(f"Verified {len(manifest['adapters'])} adapters in {args.model_root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
