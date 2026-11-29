"""Train real local benchmark candidates; select thresholds on validation only."""
import argparse
import json
from pathlib import Path
from authenticity import TASKS,digest,validate,media_vector,image_vector,audio_vector
from inspect_media import inspect,file_kind,MAX_PIXELS
from PIL import Image
import wave
from train_authenticity import fit,load_examples,metrics

def extract(path,task):
    # CIFAKE and normalized benchmark WAVs need no OCR or QR extraction.
    # These fast paths use the same feature functions as runtime.
    kind=file_kind(path.read_bytes())
    if task in ("image_generated","face_manipulation") and kind in ("PNG","JPEG"):
        with Image.open(path) as im:
            if im.format not in ("PNG","JPEG") or im.width*im.height>MAX_PIXELS or getattr(im,"n_frames",1)!=1:
                raise ValueError("IMAGE_LIMIT")
            return image_vector(im)
    if task=="synthetic_voice" and kind=="WAV":
        try:
            with wave.open(str(path),"rb") as w:
                if w.getnchannels()==1 and w.getsampwidth()==2 and w.getframerate()==16000 and w.getcomptype()=="NONE":
                    return audio_vector(w.readframes(80000))
        except wave.Error:
            pass
    report=inspect(str(path),include_auth=False)
    return media_vector(path,task,report)

def choose(model, rows):
    # Select from a fixed, prespecified grid using validation only. Abstentions
    # count as misses; no held-out test feedback is used to tune this model.
    candidates=[]
    for low,high in ((.25,.75),(.35,.65),(.40,.60),(.45,.55),(.30,.55),(.45,.70),(.20,.50),(.50,.80)):
        m=dict(model,low=low,high=high);v=metrics(m,rows)
        candidates.append(((min(v["recall"],v["specificity"]),v["f1"],v["coverage"],high-low),low,high))
    _,low,high=max(candidates)
    return low,high

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--task",choices=TASKS,required=True);p.add_argument("--root",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--dataset",required=True);p.add_argument("--license",required=True)
    p.add_argument("--license-reviewed",action="store_true",required=True)
    a=p.parse_args()
    if a.output.exists():raise FileExistsError("Use a fresh model version")
    provenance=a.manifest.with_suffix(".provenance.json")
    meta=json.loads(provenance.read_text()) if provenance.is_file() else {}
    if meta.get("fixture"):raise ValueError("Synthetic fixture not accepted in real training")
    if meta.get("manifestSha256") and meta["manifestSha256"]!=digest(a.manifest.read_bytes()):
        raise ValueError("Manifest changed since preparation")
    rows,sha=load_examples(a.root.resolve(),a.manifest,a.task,feature_loader=extract)
    print("Training",a.task,{k:len(v) for k,v in rows.items()},flush=True)
    model=fit(rows["train"],a.task)
    low,high=choose(model,rows["validation"])
    model.update(low=low,high=high,fixture=False,researchOnly=True,manifestSha256=sha,dataset=a.dataset,license=a.license,
                 thresholdPolicy="validation-only fixed grid v1",archiveSha256=meta.get("archiveSha256"),
                 splitCounts={k:len(v) for k,v in rows.items()})
    model["validation"]=metrics(model,rows["validation"])
    model["test"]=metrics(model,rows["test"])
    raw=json.dumps(model,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    env={"model":model,"sha256":digest(raw)}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x") as out:json.dump(env,out,indent=2)
    try:validate(model,a.task);eligible=True
    except ValueError:eligible=False
    print(json.dumps({"task":a.task,"candidate":str(a.output),"sha256":env["sha256"],
         "thresholds":[low,high],"splitCounts":model["splitCounts"],"validation":model["validation"],
         "test":model["test"],"minimumResearchGate":eligible,"activated":False},indent=2),flush=True)
if __name__=="__main__":main()
