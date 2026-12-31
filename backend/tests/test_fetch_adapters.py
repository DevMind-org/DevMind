"""Offline tests for the same checks used before GPU setup."""

import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from scripts import fetch_adapters as fetch

CONFIG = {"base_model_name_or_path": "base", "r": 16, "lora_alpha": 32}


def manifest(*names):
    return {
        "base_model": "base",
        "adapters": {
            name: {
                "path": f"adapters/{name}",
                "sha256": hashlib.sha256(name.encode()).hexdigest(),
                "base_model": "base",
                "r": 16,
                "lora_alpha": 32,
            }
            for name in names
        },
    }


def write_adapter(archive, folder, weights, config=CONFIG):
    archive.writestr(f"{folder}/{fetch.CONFIG}", json.dumps(config))
    archive.writestr(f"{folder}/{fetch.WEIGHTS}", weights)


def test_local_zips_and_no_download_on_second_run(tmp_path, monkeypatch):
    root = tmp_path / "models"
    registry = manifest("t1", "devops_v1")
    first, second = tmp_path / "tests.zip", tmp_path / "devops.zip"
    with ZipFile(first, "w") as archive:
        write_adapter(archive, "run/adapters/t1", b"t1")
        write_adapter(archive, "run/adapters/t1_run/checkpoint-5", b"unused")
        archive.writestr("run/unused.txt", b"ignore")
    with ZipFile(second, "w") as archive:
        write_adapter(archive, "Livrable/devops-adapter-v1/adapter", b"devops_v1")
    fetch.install(root, registry, [first, second])
    files = {f.relative_to(root).as_posix() for f in root.rglob("*") if f.is_file()}
    assert files == {
        f"adapters/{name}/{filename}"
        for name in registry["adapters"]
        for filename in [fetch.CONFIG, fetch.WEIGHTS]
    }
    monkeypatch.setattr(fetch, "download", lambda *_: pytest.fail("Unexpected download"))
    fetch.install(root, registry, url="https://huggingface.co/private")


@pytest.mark.parametrize(
    "weights,config,error",
    [
        (b"corrupt", CONFIG, "SHA-256 mismatch"),
        (b"t2", {**CONFIG, "lora_alpha": 16}, "Incompatible adapter config"),
    ],
)
def test_invalid_archive_leaves_no_partial_install(tmp_path, weights, config, error):
    source = tmp_path / "source.zip"
    with ZipFile(source, "w") as archive:
        write_adapter(archive, "adapters/t1", b"t1")
        write_adapter(archive, "adapters/t2", weights, config)
    with pytest.raises(ValueError, match=error):
        fetch.install(tmp_path, manifest("t1", "t2"), [source])
    assert not (tmp_path / "adapters").exists()


def test_missing_files_and_no_overwrite(tmp_path):
    with pytest.raises(ValueError, match="Missing adapters: t2"):
        fetch.install(tmp_path, manifest("t2"))
    directory = tmp_path / "adapters/t2"
    directory.mkdir(parents=True)
    weights = directory / fetch.WEIGHTS
    weights.write_bytes(b"existing")
    with pytest.raises(ValueError, match="Missing or unsafe file"):
        fetch.install(tmp_path, manifest("t2"))
    (directory / fetch.CONFIG).write_text(json.dumps(CONFIG))
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        fetch.install(tmp_path, manifest("t2"), url="https://huggingface.co/private")
    assert weights.read_bytes() == b"existing"


def test_no_archive_path_traversal(tmp_path):
    source = tmp_path / "source.zip"
    with ZipFile(source, "w") as archive:
        write_adapter(archive, "../t1", b"t1")
    with pytest.raises(ValueError, match="Unsafe path"):
        fetch.install(tmp_path, manifest("t1"), [source])
    assert not (tmp_path / "t1").exists()


def test_download_protects_token(monkeypatch, tmp_path):
    requests = []

    class Opener:
        def open(self, request, timeout):
            requests.append(request)
            return io.BytesIO(b"download")

    monkeypatch.setattr(fetch.urllib.request, "build_opener", lambda *_: Opener())
    monkeypatch.setenv("HF_TOKEN", "private-token")
    with pytest.raises(ValueError, match="HTTPS"):
        fetch.download("http://example.org", tmp_path / "invalid.zip")
    fetch.download("https://example.org/storage", tmp_path / "public.zip")
    fetch.download("https://huggingface.co/team/repo/resolve/main/file.zip", tmp_path / "hf.zip")
    public, private = requests
    assert not public.has_header("Authorization")
    assert private.get_header("Authorization") == "Bearer private-token"
    redirect = fetch.HTTPSRedirect().redirect_request(
        private, None, 302, "Found", {}, "https://example.org/signed"
    )
    assert not redirect.has_header("Authorization")


def test_verify_cli_offline(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("ADAPTERS_ARCHIVE_URL", "https://example.org/file.zip")
    monkeypatch.setenv("SLM_MODEL_ROOT", str(tmp_path))
    monkeypatch.setattr(fetch.sys, "argv", ["fetch_adapters.py", "--verify"])
    monkeypatch.setattr(fetch, "download", lambda *_: pytest.fail("Unexpected download"))
    assert fetch.main() == 1
    assert not list(tmp_path.iterdir())
