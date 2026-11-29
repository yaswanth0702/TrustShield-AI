"""Explicit local promotion of a reviewed model; inference restarts to reload."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
from .runtime import load, model_id

def activate(run,root):
    run=Path(run);root=Path(root)
    report=json.loads((run/"report.json").read_text())
    kind=report["task"]
    if kind not in ("sms","url") or report.get("fixture") is not False:raise ValueError("Not a real model run")
    source=run/"model.json"
    model=load(source,kind)
    raw=source.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=report["artifact_sha256"] or model_id(model)!=report["model_id"] or model["dataset_sha256"]!=report["dataset_sha256"]:
        raise ValueError("Artifact/report mismatch")
    if not report.get("test") or report["selected"]["max_export_error"]>1e-6:
        raise ValueError("Missing evaluation or export parity")
    root.mkdir(parents=True,exist_ok=True)
    dest=root/(kind+"-trained.json")
    with tempfile.NamedTemporaryFile(dir=root,delete=False) as f:
        path=Path(f.name)
        try:
            f.write(raw);f.flush()
            path.chmod(0o644) # Model weights only; accessible to container UID.
            os.replace(path,dest)
        finally:path.unlink(missing_ok=True)
    print("Activated",kind,report["model_id"],"Restart inference to load.")
def main():
    p=argparse.ArgumentParser()
    p.add_argument("run",type=Path)
    p.add_argument("--root",type=Path,default=Path("models"))
    p.add_argument("--reviewed",action="store_true",required=True)
    a=p.parse_args()
    activate(a.run,a.root)
if __name__=="__main__":main()
