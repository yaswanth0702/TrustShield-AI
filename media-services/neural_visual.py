"""Optional research-only neural face crop and short video inference."""
import json
import math
import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path
from PIL import Image
from neural_image import gate,sha
from visual_features import image,video
from transfer_features import VIDEO_ARCH,PREPROCESS,SHAPES,video_tensor

SPEC={
    "face_manipulation":("face","efficientnet-b0",[1,3,128,128]),
    "video_manipulation":("video","resnet18-lstm",[1,6,3,64,64]),
}

def validate(meta,task):
    _,architecture,_=SPEC[task]
    allowed={(architecture,"media-neural-v1")}
    if task=="video_manipulation":allowed.add((VIDEO_ARCH,PREPROCESS))
    if (meta.get("schema"),meta.get("task"))!=(1,task) or (meta.get("architecture"),meta.get("preprocessVersion")) not in allowed:
        raise ValueError("Model schema")
    if meta.get("fixture") is not False or meta.get("researchOnly") is not True:
        raise ValueError("Research review required")
    if not all(gate(meta[k]) for k in ("validation","test","independent")) or not 0<=meta["maxLogitError"]<=.001:
        raise ValueError("Research gate")
    low,high=meta["thresholds"]
    if not 0<low<high<1:raise ValueError("Thresholds")
    for k in ("externalDataset","externalLicense"):
        if not isinstance(meta.get(k),str) or not meta[k].strip():raise ValueError("Missing provenance")

@lru_cache(maxsize=2)
def load(root,version,task):
    import onnxruntime as ort
    folder=Path(root)/version
    p=folder/"metadata.json";g=folder/"visual.onnx"
    if not 0<p.stat().st_size<=65536 or not 0<g.stat().st_size<=80*1024*1024:raise ValueError("Model limit")
    raw=p.read_bytes();meta=json.loads(raw)
    if sha(raw)!=version:raise ValueError("Metadata hash")
    validate(meta,task)
    graph=g.read_bytes()
    if sha(graph)!=meta["graphSha256"]:raise ValueError("Graph hash")
    opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
    session=ort.InferenceSession(graph,sess_options=opts,providers=["CPUExecutionProvider"])
    inputs=session.get_inputs()
    if len(inputs)!=1 or inputs[0].name!="visual" or inputs[0].shape!=SHAPES.get(meta["architecture"],SPEC[task][2]) or inputs[0].type!="tensor(float)":
        raise ValueError("Input schema")
    return meta,session

def input_tensor(path,task):
    if task=="face_manipulation":
        # No face recognition/tracking here. Caller must supply a reviewed crop.
        with Image.open(path) as im:
            if im.size!=(128,128) or im.format not in ("PNG","JPEG") or getattr(im,"n_frames",1)!=1:
                raise ValueError("OUT_OF_DOMAIN_FACE_CROP")
        return image(path,128)[None]
    return video(path)[None]

def assess(path,report,task):
    name,_,_=SPEC[task]
    if os.environ.get("MEDIA_NEURAL_"+name.upper()+"_ENABLED")!="1":return None
    root=Path(os.environ.get("MEDIA_AUTH_MODELS","/auth-models"))/("neural-"+name)
    pointer=root/(name+"-neural.active")
    if not pointer.is_file():return None
    if pointer.stat().st_size>128:raise ValueError("Pointer size")
    version=pointer.read_text().strip()
    if not re.fullmatch("[a-f0-9]{64}",version):raise ValueError("Invalid version")
    meta,session=load(str(root),version,task)
    result={"task":task,"modelVersion":version,"status":"INCONCLUSIVE","score":None}
    if task=="face_manipulation" and report.get("format") not in ("PNG","JPEG"):return result
    if task=="video_manipulation" and (report.get("format")!="MP4" or not 1<=report.get("durationSeconds",0)<=10):return result
    try:x=video_tensor(path)[None] if meta["architecture"]==VIDEO_ARCH else input_tensor(path,task)
    except (ValueError,subprocess.SubprocessError):return result
    z=float(session.run(["logit"],{"visual":x})[0].item())
    if not math.isfinite(z):raise ValueError("Nonfinite score")
    s=1/(1+math.exp(-max(-40,min(40,z))))
    low,high=meta["thresholds"]
    result["score"]=round(s,6)
    if s>=high:result["status"]="MANIPULATION_SIGNALS"
    elif s<=low:result["status"]="LIMITED_SIGNALS"
    return result
