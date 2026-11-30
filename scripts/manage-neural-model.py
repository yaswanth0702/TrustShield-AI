"""Local operator registry management. Does not enable Docker or deploy to cloud."""
import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"media-services"))
from neural_image import load as image_load
from neural_voice import load as voice_load
from neural_visual import load as visual_load

def read_pointer(path):
    if not path.exists():return None
    if path.stat().st_size>128:raise ValueError("Pointer too large")
    value=path.read_text().strip()
    if not re.fullmatch("[a-f0-9]{64}",value):raise ValueError("Invalid pointer")
    return value

def write_pointer(path,value):
    if value is None:
        path.unlink(missing_ok=True);return
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".pointer-")
    try:
        with os.fdopen(fd,"w") as out:
            out.write(value+"\n");out.flush();os.fsync(out.fileno())
        os.chmod(tmp,0o644)
        os.replace(tmp,path)
    finally:Path(tmp).unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("task",choices=("image","voice","face","video"));p.add_argument("action",choices=("status","activate","rollback","disable"))
    p.add_argument("--version");p.add_argument("--reviewed-local-research",action="store_true")
    a=p.parse_args()
    root=ROOT/"models/media-auth"/("neural-"+a.task)
    root.mkdir(parents=True,exist_ok=True)
    pointer=root/(a.task+"-neural.active");previous=root/(a.task+"-neural.previous")
    if a.action=="status":
        print(json.dumps({"task":a.task,"activePointer":read_pointer(pointer),"previousPointer":read_pointer(previous),
            "bundles":[d.name for d in sorted(root.iterdir()) if d.is_dir() and re.fullmatch("[a-f0-9]{64}",d.name)],
            "note":"Pointer status is not a runtime health check; Compose feature flag must also be enabled."},indent=2))
        return
    if a.action=="disable":
        current=read_pointer(pointer)
        if current:write_pointer(previous,current)
        write_pointer(pointer,None)
        print("Neural pointer disabled. A separately configured statistical baseline may still run.")
        return
    if not a.reviewed_local_research:raise SystemExit("Explicit --reviewed-local-research is required")
    version=read_pointer(previous) if a.action=="rollback" else a.version
    if not version or not re.fullmatch("[a-f0-9]{64}",version):raise ValueError("A valid reviewed version is required")
    load={"image":image_load,"voice":voice_load,"face":lambda r,v:visual_load(r,v,"face_manipulation"),"video":lambda r,v:visual_load(r,v,"video_manipulation")}[a.task]
    meta,session=load(str(root),version) # integrity, schema, gates and actual CPU graph load
    print(json.dumps({"version":version,"independent":meta["independent"],"externalDataset":meta["externalDataset"]},indent=2))
    current=read_pointer(pointer)
    if current!=version:
        write_pointer(previous,current)
        write_pointer(pointer,version)
    print("Local research pointer updated:",version,"; verify runtime separately.")
if __name__=="__main__":main()
