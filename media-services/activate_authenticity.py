"""Explicit operator-reviewed experimental activation; never load pickle or remote weights."""
import argparse
import json
import os
import tempfile
from pathlib import Path
from authenticity import TASKS,MAX_ARTIFACT,digest,validate

def main():
    p=argparse.ArgumentParser()
    p.add_argument("candidate",type=Path);p.add_argument("--registry",type=Path,required=True)
    p.add_argument("--reviewed-research-use",action="store_true",required=True)
    a=p.parse_args()
    if a.candidate.stat().st_size>MAX_ARTIFACT:raise ValueError("MODEL_SIZE")
    raw=a.candidate.read_bytes();env=json.loads(raw);model=env["model"]
    canonical=json.dumps(model,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    if digest(canonical)!=env["sha256"]:raise ValueError("MODEL_HASH")
    if model["task"] not in TASKS:raise ValueError("MODEL_TASK")
    validate(model,model["task"])
    a.registry.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=a.registry,delete=False) as f:
        f.write(raw);temp=Path(f.name)
    try:os.chmod(temp,0o644);os.replace(temp,a.registry/(model["task"]+".active.json"))
    finally:temp.unlink(missing_ok=True)
    print("Activated experimental model:",model["task"],env["sha256"])
if __name__=="__main__":main()
