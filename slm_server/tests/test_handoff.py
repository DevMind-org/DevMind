import json
import sys
from contextlib import contextmanager, nullcontext
from types import SimpleNamespace

import pytest

from slm_server.config import ADAPTERS, REGISTRY, TEST_SPEC
from slm_server.contracts import Diagnosis, Scenario
from slm_server.prompts import Inputs, render
from slm_server.runtime import Runtime


@pytest.mark.parametrize("stage", ["t1", "t2", "t3", "t4"])
def test_training_contract(stage):
    spec = TEST_SPEC["stages"][stage]
    assert ADAPTERS[stage]["system_prompt"] == spec["system"]
    data = Inputs(
        language="java",
        framework="junit5",
        source_file="Adder.java",
        focal_code="CODE",
        context="extra project text",
        test="TEST",
        traceback="TRACE",
        existing_tests="EXISTING",
    )
    header = f"[STAGE {stage.upper()}]\n[LANGUAGE] java\n[FRAMEWORK] junit5\n"
    expected = spec["user_template"].format(
        header=header,
        focal_code="CODE",
        source_path="Adder.java",
        test_code="TEST",
        traceback="TRACE",
        existing_tests="EXISTING",
    )
    assert render(stage, data) == expected


def test_shapes_and_experimental_prompt():
    assert set(Scenario.model_fields) == set(TEST_SPEC["stages"]["t1"]["expected_json_item_keys"])
    assert set(Diagnosis.model_fields) == set(TEST_SPEC["stages"]["t3"]["expected_json_keys"])
    text = render("t2_v4", Inputs(focal_code="DO NOT USE", context="project"))
    assert (
        text
        == "[STAGE T2]\n[LANGUAGE] python\n[FRAMEWORK] pytest\n[CONTEXT]\nsource_file: example.py\nproject"
    )


def test_shared_runtime_routes_and_decoding(monkeypatch, tmp_path):
    calls, loads = [], []
    for name in ["t1", "t2", "t3", "t4", "t2_v4"]:
        directory = tmp_path / "adapters" / name
        directory.mkdir(parents=True)
        import hashlib
        (directory / "adapter_model.safetensors").write_bytes(b"test fixture")
        monkeypatch.setitem(ADAPTERS[name],"sha256",hashlib.sha256(b"test fixture").hexdigest())
        (directory / "adapter_config.json").write_text(
            json.dumps(
                {
                    "r": 16,
                    "lora_alpha": ADAPTERS[name]["lora_alpha"],
                    "base_model_name_or_path": REGISTRY["base_model"],
                }
            )
        )
    monkeypatch.setenv("SLM_MODEL_ROOT", str(tmp_path))
    monkeypatch.delenv("T2_REPETITION_PENALTY", raising=False)

    class IDs:
        shape = (1, 3)

        def to(self, device):
            return self

        def __getitem__(self, key):
            return [151645]

    class Base:
        device = "cuda:0"
        config = SimpleNamespace(max_position_embeddings=4096)
        active = None

        @classmethod
        def from_pretrained(cls, model, device_map, revision):
            assert revision == REGISTRY["base_revision"]
            loads.append((model, device_map))
            return cls()

        def eval(self):
            return self

        def generate(self, ids, **kwargs):
            calls.append((self.active, kwargs))
            return IDs()

    class Peft(Base):
        @classmethod
        def from_pretrained(cls, base, path, adapter_name):
            model = cls()
            model.peft_config = {adapter_name: True}
            return model

        def load_adapter(self, path, adapter_name):
            self.peft_config[adapter_name] = True

        def set_adapter(self, name):
            self.active = name

        @contextmanager
        def disable_adapter(self):
            saved, self.active = self.active, None
            try:
                yield
            finally:
                self.active = saved

    tokenizer = SimpleNamespace(
        eos_token_id=151645,
        apply_chat_template=lambda *a, **kw: IDs(),
        decode=lambda *a, **kw: "output",
    )
    monkeypatch.setitem(
        sys.modules,
        "transformers",
        SimpleNamespace(
            AutoModelForCausalLM=Base,
            AutoTokenizer=SimpleNamespace(from_pretrained=lambda model, revision: tokenizer if revision == REGISTRY["base_revision"] else None),
        ),
    )
    monkeypatch.setitem(sys.modules, "peft", SimpleNamespace(PeftModel=Peft))
    monkeypatch.setitem(
        sys.modules,
        "torch",
        SimpleNamespace(
            inference_mode=nullcontext,
            ones_like=lambda x: x,
            cuda=SimpleNamespace(memory_allocated=lambda: 0),
        ),
    )
    runtime = Runtime()
    for name in [
        "base_dockerfile",
        "t1",
        "t2",
        "t3",
        "t4",
        "t2_v4",
        "base_dockerfile",
        "t2_ft",
        "t1",
    ]:
        runtime.generate(name, "prompt", {})
    assert loads == [(REGISTRY["base_model"], {"": 0})]
    assert [name for name, _ in calls] == [None, "t1", None, "t3", "t4", "t2_v4", None, "t2", "t1"]
    assert [kw["max_new_tokens"] for _, kw in calls[1:6]] == [512, 1024, 384, 512, 1024]
    assert all(kw["eos_token_id"] == [151643, 151645] and not kw["do_sample"] for _, kw in calls)
    assert calls[2][1]["repetition_penalty"] == calls[5][1]["repetition_penalty"] == 1.08
