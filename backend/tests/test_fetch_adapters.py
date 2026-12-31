"""Offline tests for the same checks used before GPU setup."""

import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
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


class Response(io.BytesIO):
    def __init__(self, body=b"", *, status=200, length=None, content_range=None):
        super().__init__(body)
        self.status = status
        self.headers = {"Content-Length": str(len(body) if length is None else length)}
        if content_range is not None:
            self.headers["Content-Range"] = content_range


def mock_https(monkeypatch, *responses):
    pending = iter(responses)
    requests = []

    def open_request(request, timeout):
        requests.append(request)
        response = next(pending)
        if isinstance(response, Exception):
            raise response
        return response

    opener = SimpleNamespace(open=open_request)
    monkeypatch.setattr(fetch.urllib.request, "build_opener", lambda *_: opener)
    return requests


def test_interrupted_install_resumes_and_still_verifies(tmp_path, monkeypatch, capsys):
    data = io.BytesIO()
    with ZipFile(data, "w") as archive:
        write_adapter(archive, "adapters/t1", b"t1")
    zip_bytes = data.getvalue()
    size = len(zip_bytes)
    url = "https://example.org/file.zip"
    requests = mock_https(
        monkeypatch,
        Response(zip_bytes[:17], length=size),
        Response(zip_bytes[17:], status=206, content_range=f"bytes 17-{size - 1}/{size}"),
    )
    with pytest.raises(ValueError, match="resume"):
        fetch.install(tmp_path, manifest("t1"), url=url)
    assert not (tmp_path / "adapters/t1").exists()
    fetch.install(tmp_path, manifest("t1"), url=url)
    assert requests[1].get_header("Range") == "bytes=17-"
    assert "Resuming" in capsys.readouterr().err
    assert not list(tmp_path.rglob("*.part"))
    fetch.install(tmp_path, manifest("t1"))  # Verify the installed pair offline.


@pytest.mark.parametrize("server", ["ignore", "reject", "wrong-offset"])
def test_range_response_cannot_silently_append_wrong_bytes(tmp_path, monkeypatch, server):
    url = "https://example.org/file.zip"
    destination = tmp_path / "test.zip"
    second = {
        "ignore": Response(b"new"),
        "reject": HTTPError(url, 416, "Range Not Satisfiable", {}, None),
        "wrong-offset": Response(b"x", status=206, content_range="bytes 1-1/2"),
    }
    mock_https(monkeypatch, Response(b"old", length=4), second[server], Response(b"new"))
    with pytest.raises(ValueError, match="resume"):
        fetch.download(url, destination)
    if server == "wrong-offset":
        with pytest.raises(ValueError, match="server range"):
            fetch.download(url, destination)
        assert not destination.exists()
    else:
        fetch.download(url, destination)
        assert destination.read_bytes() == b"new"


def test_private_github_release_keeps_credentials_at_api_origin(tmp_path, monkeypatch):
    url = "https://github.com/org/repo/releases/download/v1/weights.zip"
    metadata = {"assets": [{"name": "weights.zip", "id": 314}]}
    requests = mock_https(monkeypatch, Response(json.dumps(metadata).encode()), Response(b"data"))
    monkeypatch.setenv("GH_TOKEN", "github-test")
    monkeypatch.setenv("HF_TOKEN", "hf-test")
    fetch.download(url, tmp_path / "gh.zip")
    assert [req.full_url for req in requests] == [
        "https://api.github.com/repos/org/repo/releases/tags/v1",
        "https://api.github.com/repos/org/repo/releases/assets/314",
    ]
    assert requests[1].get_header("Accept") == "application/octet-stream"
    for request in requests:
        assert request.get_header("Authorization") == "Bearer github-test"
        redirected = fetch.HTTPSRedirect().redirect_request(
            request, None, 302, "Found", {}, "https://example.org/signed"
        )
        assert not redirected.has_header("Authorization")
        with pytest.raises(ValueError, match="HTTPS"):
            fetch.HTTPSRedirect().redirect_request(
                request, None, 302, "Found", {}, "http://example.org/signed"
            )


def test_public_github_cli_override_and_redacted_auth_error(tmp_path, monkeypatch, capsys):
    url = "https://github.com/org/repo/releases/download/v1/weights.zip"
    requests = mock_https(monkeypatch, HTTPError(url, 404, "sensitive details", {}, None))
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setenv("ADAPTERS_ARCHIVE_URL", "https://example.org/other.zip")
    monkeypatch.setenv("SLM_MODEL_ROOT", str(tmp_path))
    monkeypatch.setattr(fetch.sys, "argv", ["fetch_adapters.py", "--url", url])
    assert fetch.main() == 1
    assert requests[0].full_url == url
    assert not requests[0].has_header("Authorization")
    msg = capsys.readouterr().err
    assert "HTTP 404" in msg and "GH_TOKEN" in msg and "sensitive details" not in msg


def test_disk_preflight_for_download_and_extraction(tmp_path, monkeypatch):
    mock_https(monkeypatch, Response(b"data"))
    monkeypatch.setattr(fetch.shutil, "disk_usage", lambda _: SimpleNamespace(free=1))
    with pytest.raises(ValueError, match="Not enough disk space"):
        fetch.download("https://example.org/file.zip", tmp_path / "download.zip")
    assert not list(tmp_path.iterdir())
    source = tmp_path / "source.zip"
    with ZipFile(source, "w") as archive:
        write_adapter(archive, "adapters/t1", b"t1")
    with pytest.raises(ValueError, match="Not enough disk space"):
        fetch.install(tmp_path, manifest("t1"), [source])
    assert not (tmp_path / "adapters").exists()


def test_rejects_credentials_in_url_and_bad_token_before_network(tmp_path, monkeypatch):
    requests = mock_https(monkeypatch)
    with pytest.raises(ValueError, match="HTTPS"):
        fetch.download("https://name:password@example.org/data.zip", tmp_path / "bad.zip")
    monkeypatch.setenv("HF_TOKEN", "hidden\r\nvalue")
    with pytest.raises(ValueError, match="token") as error:
        fetch.download("https://huggingface.co/team/repo/resolve/main/zip", tmp_path / "hf.zip")
    assert "hidden" not in str(error.value)
    assert not requests


def test_default_release_hash_checked_before_extraction(tmp_path, monkeypatch):
    mock_https(monkeypatch, Response(b"unexpected archive"))
    with pytest.raises(ValueError, match="Release ZIP SHA-256 mismatch"):
        fetch.install(tmp_path, manifest("t1"), url=fetch.DEFAULT_ARCHIVE_URL)
    assert not (tmp_path / "adapters/t1").exists()


def test_local_zip_does_not_trigger_default_download(tmp_path, monkeypatch):
    source = tmp_path / "one.zip"
    with ZipFile(source, "w") as archive:
        write_adapter(archive, "adapters/t1", b"t1")
    monkeypatch.delenv("ADAPTERS_ARCHIVE_URL", raising=False)
    monkeypatch.setenv("SLM_MODEL_ROOT", str(tmp_path / "empty"))
    monkeypatch.setattr(fetch, "download", lambda *a, **kw: pytest.fail("Unexpected network"))
    monkeypatch.setattr(fetch.sys, "argv", ["fetch_adapters.py", str(source)])
    assert fetch.main() == 1
    assert not (tmp_path / "empty/adapters/t1").exists()


def test_cli_default_source_installs_then_verifies_ten_fixture_pairs(tmp_path, monkeypatch):
    names = tuple(fetch.yaml.safe_load(fetch.MANIFEST.read_text(encoding="utf-8"))["adapters"])
    assert len(names) == 10
    registry = tmp_path / "models.yaml"
    registry.write_text(json.dumps(manifest(*names)), encoding="utf-8")
    data = io.BytesIO()
    with ZipFile(data, "w") as archive:
        for name in names:
            write_adapter(archive, f"adapters/{name}", name.encode())
    requests = mock_https(monkeypatch, Response(data.getvalue()))
    monkeypatch.setattr(fetch, "MANIFEST", registry)
    monkeypatch.setattr(
        fetch, "DEFAULT_ARCHIVE_SHA256", hashlib.sha256(data.getvalue()).hexdigest()
    )
    monkeypatch.setenv("GITHUB_TOKEN", "must-not-be-sent")
    monkeypatch.delenv("ADAPTERS_ARCHIVE_URL", raising=False)
    monkeypatch.setenv("SLM_MODEL_ROOT", str(tmp_path / "empty"))
    monkeypatch.setattr(fetch.sys, "argv", ["fetch_adapters.py"])
    assert fetch.main() == 0
    assert requests[0].get_header("Authorization") is None
    monkeypatch.setattr(fetch.sys, "argv", ["fetch_adapters.py", "--verify"])
    assert fetch.main() == 0
    assert len(requests) == 1
