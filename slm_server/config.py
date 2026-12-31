import json
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / "slm_server/.env")
REGISTRY = yaml.safe_load((ROOT / "handoff/models.yaml").read_text(encoding="utf-8"))
TEST_SPEC = json.loads((ROOT / "handoff/test_prompts_t1_t4.json").read_text(encoding="utf-8"))
ADAPTERS = REGISTRY["adapters"]


BASE_ROUTES = {"base_docs", "base_dockerfile", "base_review", "t2"}


def adapter_key(route):
    return "t2" if route == "t2_ft" else route


def mock_enabled():
    return os.getenv("MOCK_SLM", "1") == "1"


def weights(adapter):
    return Path(os.getenv("SLM_MODEL_ROOT", ROOT / "models")) / ADAPTERS[adapter]["path"]
