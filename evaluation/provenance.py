"""Summarize team handoffs without redistributing training/evaluation text or loading pickle."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def sha(f):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def collect(archives,raw):
    record={"archives":{},"checkpoints":{},"evaluations":{}}
    for filename in ("adapters_v1.zip","results(1).zip","slm_missing_for_devmind.zip"):
        path=archives/filename
        record["archives"][filename]=sha(path)
        with zipfile.ZipFile(path) as files:
            for name in files.namelist():
                if name.endswith("/trainer_state.json"):
                    state=json.loads(files.read(name))
                    record["checkpoints"][name]={k:state[k] for k in ("epoch","global_step","train_batch_size")}
                if name.endswith("/README.md") and "checkpoint" not in name and "unsloth" in files.read(name).decode().lower():
                    record.setdefault("unsloth_cards",[]).append(name)
    for file in sorted(raw.rglob("*.json")):
        data=json.loads(file.read_text(encoding="utf8"))
        rows=data if isinstance(data,list) else data.get("rows",data.get("records",[]))
        counts={"sha256":sha(file),"n":len(rows)}
        for key in ("fenced","parsed","passed","raw_ok","clean_ok","cause_ok","truncated","loop","clean_parse"):
            values=[x[key] for x in rows if x.get(key) is not None]
            if values:
                counts[key]={"positive":sum(bool(v) for v in values),"known":len(values)}
        record["evaluations"][file.relative_to(raw).as_posix()]=counts
    return record


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("archives",type=Path)
    parser.add_argument("raw",type=Path)
    args=parser.parse_args()
    Path("handoff/provenance.json").write_text(json.dumps(collect(args.archives,args.raw),indent=2)+"\n")
