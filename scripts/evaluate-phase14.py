"""Run existing gated exporters against prepared, reviewed benchmarks. No activation."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data/media-auth"
CONFIG={"image":("image_generated-v2","cifake-neural-v2","export_image.py"),
        "voice":("synthetic_voice-v3","asvspoof-neural-v2","export_voice.py"),
        "face":("face_manipulation-v1","face-neural","export_visual.py"),
        "video":("video_manipulation-v1","video-neural","export_visual.py")}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("task",choices=CONFIG)
    p.add_argument("--reviewed-independent-research",action="store_true",required=True)
    a=p.parse_args()
    name,original,export=CONFIG[a.task]
    external=DATA/("independent-"+a.task);original=DATA/original
    candidate=ROOT/"models/media-neural"/name
    registry=ROOT/"models/media-auth"/("neural-"+a.task)
    meta=json.loads((external/"manifest.provenance.json").read_text())
    if meta.get("fixture") is not False or meta.get("mode")!="external":raise ValueError("Need real external benchmark")
    source=external/"acquisition.json"
    description=meta["dataset"]
    if source.exists():
        details=json.loads(source.read_text())
        description+=" "+str(details.get("revision") or details.get("archiveSha256") or "")
    cmd=[sys.executable,str(ROOT/"media-neural"/export),"--candidate",str(candidate),
         "--original-root",str(original),"--original-manifest",str(original/"manifest.csv"),
         "--external-root",str(external),"--external-manifest",str(external/"manifest.csv"),
         "--external-dataset",description,"--external-license",meta["license"],
         "--registry",str(registry),"--reviewed-independent-research"]
    logs=ROOT/"models/media-neural/evaluation-logs";logs.mkdir(parents=True,exist_ok=True)
    import datetime
    filename=logs/(a.task+"-"+datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".log")
    with filename.open("x") as out:
        proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        for line in proc.stdout:
            print(line,end="",flush=True);out.write(line);out.flush()
        code=proc.wait()
    print("Evaluation log:",filename)
    print("No active pointer changed.")
    raise SystemExit(code)
if __name__=="__main__":main()
