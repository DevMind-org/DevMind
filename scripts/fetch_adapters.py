"""Install only verified DevMind LoRA pairs. No model libraries required."""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

import yaml

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "handoff/models.yaml"
CONFIG = "adapter_config.json"
WEIGHTS = "adapter_model.safetensors"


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
        for member in source.infolist():
            path = PurePosixPath(member.filename.replace("\\", "/"))
            if path.name not in (CONFIG, WEIGHTS) or member.is_dir():
                continue
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(f"Unsafe path in {archive.name}: {path}")
            name = path.parent.name
            if path.parent.parts[-2:] == ("devops-adapter-v1", "adapter"):
                name = "devops_v1"
            if (
                name not in missing
            ):  # Skip training checkpoints, other versions and installed pairs.
                continue
            if member.file_size > (1 if path.name == CONFIG else 256) * 1024**2:
                raise ValueError(f"Oversized file in {archive.name}: {path}")
            directory = stage / name
            directory.mkdir(exist_ok=True)
            with source.open(member) as reader, (directory / path.name).open("xb") as writer:
                shutil.copyfileobj(reader, writer, 1024**2)


class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != "https":
            raise ValueError("Refusing insecure archive redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url: str, destination: Path) -> None:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("ADAPTERS_ARCHIVE_URL must be an HTTPS URL without credentials")
    request = urllib.request.Request(url)
    if parsed.hostname == "huggingface.co" and (token := os.getenv("HF_TOKEN")):
        # Signed download redirects must never carry the user's private HF token.
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    opener = urllib.request.build_opener(HTTPSRedirect())
    with opener.open(request, timeout=120) as response, destination.open("xb") as writer:
        while block := response.read(1024**2):
            if writer.tell() + len(block) > 4 * 1024**3:
                raise ValueError("Archive exceeds 4 GiB")
            writer.write(block)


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
        raise ValueError(hint + ". Supply local ZIPs or set ADAPTERS_ARCHIVE_URL.")

    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root, prefix=".fetch-") as temp:
        stage = Path(temp)
        for archive in archives:
            stage_zip(archive, stage, set(pending))
        remaining = {name for name in pending if not (stage / name).is_dir()}
        if remaining and url:
            downloaded = stage / "download.zip"
            download(url, downloaded)
            stage_zip(downloaded, stage, remaining)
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
    parser.add_argument("--verify", action="store_true", help="Never download or install files")
    parser.add_argument(
        "--model-root", type=Path, default=os.getenv("SLM_MODEL_ROOT", ROOT / "models")
    )
    args = parser.parse_args()
    if args.verify and args.archives:
        parser.error("--verify cannot be combined with ZIP paths")
    try:
        manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
        url = None if args.verify else os.getenv("ADAPTERS_ARCHIVE_URL")
        install(args.model_root, manifest, args.archives, url)
    except (ValueError, OSError, KeyError, zipfile.BadZipFile, yaml.YAMLError) as exc:
        print(f"Adapter verification failed: {exc}", file=sys.stderr)
        return 1
    print(f"Verified {len(manifest['adapters'])} adapters in {args.model_root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
