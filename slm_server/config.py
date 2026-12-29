import json
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / "slm_server/.env")
REGISTRY = yaml.safe_load((ROOT / "handoff/models.yaml").read_text(encoding="utf-8"))
TEST_SPEC = json.loads((ROOT / "handoff/test_prompts_t1_t4.json").read_text(encoding="utf-8"))
# DevOps is reserved separately until it has an entry in the model handoff.
ADAPTERS = {**REGISTRY["adapters"]}
ADAPTERS.setdefault(
    "devops_v1",
    dict(
        path="adapters/devops_v1",
        r=16,
        lora_alpha=16,
        system_prompt=os.getenv("DEVOPS_SYSTEM_PROMPT"),
        base_model=REGISTRY["base_model"],
    ),
)


def mock_enabled():
    return os.getenv("MOCK_SLM", "1") == "1"


def weights(adapter):
    return Path(os.getenv("SLM_MODEL_ROOT", ROOT / "models")) / ADAPTERS[adapter]["path"]
