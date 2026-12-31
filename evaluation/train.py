"""A tiny original, licensed-with-this-project calibration set and real QLoRA run."""

import hashlib
import json
from pathlib import Path
import random

from evaluation.study import SMALL, REVS, OUT
from evaluation.tasks import SYSTEM, TASKS

EXAMPLES = [
    ("Does this function double every integer correctly?\ndef twice(v): return v+v", "YES"),
    ("Does this return the last element of any nonempty list?\ndef tail(xs): return xs[0]", "NO"),
    ("Is this incorrect for a zero input when the result must be one?\ndef f(n): return n+1", "NO"),
    ("Does this implementation fail for empty strings?\ndef initial(s): return s[0]", "YES"),
    (
        "Does this meet a strict minimum age of 18 (age must exceed 18)?\ndef admit(age): return age>=18",
        "NO",
    ),
    ("Is a one-element list mishandled here?\ndef last(a): return a[-1]", "NO"),
    ("Is division by zero possible?\ndef ratio(n,d): return n/d", "YES"),
    (
        "Is the upper endpoint incorrectly excluded for the interval [4,6]?\ndef member(n): return 4<=n<6",
        "YES",
    ),
    (
        "Is this a command injection risk with untrusted s?\ndef cmd(s): return os.system('ls '+s)",
        "YES",
    ),
    (
        "Does this safely avoid command injection by ignoring user text?\ndef cmd(s): return 'constant'",
        "YES",
    ),
    ("Can user data be executed as Python here?\ndef calc(x): return int(x)", "NO"),
    ("Does this expose a path traversal risk?\ndef path(name): return '/tmp/'+name", "YES"),
    ("Does this leak the supplied value?\ndef log(value): print('[hidden]')", "NO"),
    (
        "Does this implementation incorrectly handle negative integers?\ndef square(n): return n*n",
        "NO",
    ),
    ("Does this mishandle zero for nonpositive values?\ndef nonpos(n): return n<0", "YES"),
    ("Is this implementation missing the last item?\ndef copy(xs): return xs[:]", "NO"),
]
DEST = Path(".devmind/calibration")


def train():
    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    seed = 137
    torch.manual_seed(seed)
    rng = random.Random(seed)
    assert len(set(x for x, y in EXAMPLES)) == len(EXAMPLES)
    assert not set(x for x, y in EXAMPLES).intersection(TASKS.values())
    tokenizer = AutoTokenizer.from_pretrained(SMALL, revision=REVS[SMALL])
    model = AutoModelForCausalLM.from_pretrained(
        SMALL,
        revision=REVS[SMALL],
        device_map={"": 0},
        dtype=torch.float16,
        attn_implementation="sdpa",
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16, bnb_4bit_quant_type="nf4"
        ),
    )
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=False)
    model = get_peft_model(
        model,
        LoraConfig(
            r=8,
            lora_alpha=16,
            lora_dropout=0.0,
            target_modules=["q_proj", "v_proj"],
            task_type="CAUSAL_LM",
        ),
    )
    model.train()
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=0.0002)
    data = []
    for question, label in EXAMPLES:
        messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": question + "\nReply only YES or NO."},
        ]
        prefix = tokenizer.apply_chat_template(
            messages, add_generation_prompt=True, return_dict=False
        )
        ids = prefix + tokenizer.encode(label, add_special_tokens=False) + [tokenizer.eos_token_id]
        data.append((ids, len(prefix)))
    losses = []
    for epoch in range(3):
        rng.shuffle(data)
        epoch_losses = []
        for ids, start in data:
            x = torch.tensor([ids], device="cuda")
            labels = x.clone()
            labels[:, :start] = -100
            optimizer.zero_grad()
            loss = model(input_ids=x, labels=labels, use_cache=False).loss
            assert torch.isfinite(loss)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            epoch_losses.append(float(loss.detach()))
        losses.append(sum(epoch_losses) / len(data))
        print(epoch + 1, losses[-1], flush=True)
    model.save_pretrained(DEST)
    OUT.mkdir(exist_ok=True)
    info = dict(
        model=SMALL,
        revision=REVS[SMALL],
        seed=seed,
        train_size=len(data),
        epoch_losses=losses,
        trainable=model.get_nb_trainable_parameters()[0],
        peak_mib=torch.cuda.max_memory_allocated() / 2**20,
        data_sha256=hashlib.sha256(json.dumps(EXAMPLES).encode()).hexdigest(),
        exact_overlap=0,
        sha256=hashlib.sha256((DEST / "adapter_model.safetensors").read_bytes()).hexdigest(),
    )
    (OUT / "training.json").write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    train()
