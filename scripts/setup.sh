#!/usr/bin/env bash
# Host bootstrap for Linux and WSL. Run from a Linux checkout on WSL.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: bash scripts/setup.sh [--mock|--gpu] [--lab-only] [--check] [--adapters-only]
                        [--archive PATH ... | --url HTTPS_URL]
  --mock      Skip CUDA, LoRA and hadolint. The main platform still uses Ollama.
  --gpu       Require a CUDA GPU and verified adapters. Default: detect with nvidia-smi.
  --lab-only  Skip the main platform (Ollama, Docker, PostgreSQL and Redis).
  --check     Check prerequisites only. Do not install, start or download anything.
  --adapters-only  Install and verify all ten adapters, without GPU, Node or Docker.
  --archive   Use a local ZIP instead of the public release. Repeat for separate archives.
  --url       Override the published release with a direct HTTPS asset URL.
Optional ADAPTERS_ARCHIVE_URL, HF_TOKEN or GH_TOKEN for custom hosting.
EOF
}

fail() { printf 'Setup failed: %s\n' "$*" >&2; exit 1; }
require() { command -v "$1" >/dev/null 2>&1 || fail "Install $1 first."; }

mode=auto
platform=1
check=0
adapters_only=0
archives=()
while (($#)); do
  case "$1" in
    --mock|--gpu)
      [[ $mode == auto ]] || fail "Choose only one of --mock and --gpu."
      mode=${1#--}
      ;;
    --lab-only) platform=0 ;;
    --check) check=1 ;;
    --adapters-only) adapters_only=1 ;;
    --url)
      [[ $# -gt 1 && "$2" == https://* ]] || fail "Expected --url followed by an HTTPS asset URL."
      export ADAPTERS_ARCHIVE_URL="$2"
      shift
      ;;
    --archive)
      [[ $# -gt 1 && -r "$2" && -f "$2" ]] || fail "Expected --archive followed by a ZIP file."
      if [[ "$2" == /* ]]; then archives+=("$2"); else archives+=("$PWD/$2"); fi
      shift
      ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; fail "Unknown option: $1" ;;
  esac
  shift
done

cd "$(dirname "$0")/.."
python=${PYTHON:-python3}
if [[ -x .venv/bin/python ]]; then
  python=.venv/bin/python
elif [[ -e .venv ]]; then
  fail "Existing .venv is not a Linux venv. Use a separate Linux/WSL checkout."
fi
require "$python"
"$python" -c 'import sys, venv, ensurepip; assert (3,11) <= sys.version_info[:2] <= (3,13)' ||
  fail "Use Python 3.11–3.13 with venv (e.g. PYTHON=python3.12)."
if ((adapters_only)); then
  [[ $mode == auto ]] || fail "Use --adapters-only separately from --mock or --gpu."
  if ((check)); then echo "Python prerequisites OK for adapter installation."; exit 0; fi
  if [[ ! -x .venv/bin/python ]]; then "$python" -m venv .venv; fi
  python=.venv/bin/python
  "$python" -c 'import yaml' 2>/dev/null || "$python" -m pip install 'PyYAML==6.0.2'
  "$python" scripts/fetch_adapters.py "${archives[@]}"
  exec "$python" scripts/fetch_adapters.py --verify
fi

require node
require npm
node -e 'const [m,n]=process.versions.node.split(".").map(Number); process.exit(m>22 || (m===22 && n>=12) ? 0 : 1)' ||
  fail "Use Node 22.12+ or Node 24."

if ((platform)); then
  require docker
  docker compose version >/dev/null || fail "Install Docker Compose v2."
  docker info >/dev/null || fail "Start the Docker daemon and check access."
  require ollama
fi

mock=1
if [[ $mode != mock ]]; then
  if command -v nvidia-smi >/dev/null && nvidia-smi -L 2>/dev/null | grep -q '^GPU '; then
    mock=0
    require hadolint
    hadolint --version
  elif [[ $mode == gpu ]]; then
    fail "No NVIDIA GPU detected. Check the driver or use --mock."
  fi
fi
echo "Prerequisites OK. MOCK_SLM=$mock"
if ((check)); then exit 0; fi

if [[ ! -x .venv/bin/python ]]; then "$python" -m venv .venv; fi
python=.venv/bin/python
"$python" -m pip install -r requirements.txt
npm ci --prefix frontend

if (( ! mock )); then
  if [[ -n "${TORCH_INDEX_URL:-}" ]]; then
    "$python" -m pip install "torch${TORCH_VERSION:+==$TORCH_VERSION}" --index-url "$TORCH_INDEX_URL"
  fi
  "$python" -m pip install -r slm_server/requirements-gpu.txt
  "$python" -c 'import torch, bitsandbytes, peft; print(torch.cuda.get_device_name(0))' ||
    fail "PyTorch cannot use CUDA. Check the driver and TORCH_INDEX_URL, or run --mock."
  "$python" scripts/fetch_adapters.py "${archives[@]}"
fi

if ((platform)); then
  if [[ ! -e .env ]]; then
    (umask 077; "$python" - <<'PY'
from pathlib import Path
import secrets

env = Path(".env.example").read_text()
env = env.replace("replace-this-password", secrets.token_hex(24))
env = env.replace("replace-with-a-random-secret-at-least-32-characters", secrets.token_hex(32))
container_urls = [f"COMPOSE_{line}" for line in env.splitlines()
                  if line.startswith(("DATABASE_URL=", "REDIS_URL=", "OLLAMA_BASE_URL="))]
env = env.replace("@postgres:", "@127.0.0.1:").replace("redis://redis:", "redis://127.0.0.1:")
with Path(".env").open("x") as file:
    file.write(env.replace("http://host.docker.internal:", "http://127.0.0.1:"))
    file.write("\n" + "\n".join(container_urls) + "\n")
PY
    )
  else
    echo "Keeping .env. Check that DATABASE_URL, REDIS_URL and OLLAMA_BASE_URL point to host ports."
  fi

  docker build -t efficient-slm-sandbox:local devops/sandbox
  docker build -t efficient-slm-semgrep-mcp:local devops/semgrep-mcp
  docker compose up -d --wait postgres redis
  if ! ollama list >/dev/null 2>&1; then
    mkdir -p .devmind
    nohup ollama serve </dev/null >.devmind/ollama.log 2>&1 &
    for attempt in {1..30}; do
      if ollama list >/dev/null 2>&1; then break; fi
      sleep 1
    done
    ollama list >/dev/null 2>&1 || fail "Ollama did not start. See .devmind/ollama.log."
  fi
  for model in qwen2.5-coder:7b phi4-mini:latest; do
    if ! ollama show "$model" >/dev/null 2>&1; then ollama pull "$model"; fi
    ollama show "$model" >/dev/null
  done
fi

if [[ ! -e slm_server/.env ]]; then
  (set -C; umask 077; printf 'MOCK_SLM=%s\n' "$mock" >slm_server/.env)
else
  echo "Keeping slm_server/.env. The explicit MOCK_SLM command below takes precedence."
fi
echo "Adapter Lab: MOCK_SLM=$mock .venv/bin/python -m backend.demo"
echo "Open http://127.0.0.1:5174/adapter-lab"
if ((platform)); then
  echo "Dashboard API: .venv/bin/python -m uvicorn backend.app.main:app --port 8000"
  echo "Dashboard UI: npm run dev --prefix frontend -- --host localhost --strictPort"
fi
