import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / "slm_server/.env")
REGISTRY = yaml.safe_load((ROOT / "handoff/models.yaml").read_text(encoding="utf-8"))
ADAPTERS = REGISTRY["adapters"]


def mock_enabled():
    return os.getenv("MOCK_SLM", "1") == "1"


def weights(adapter):
    return ROOT / ADAPTERS[adapter]["path"]
