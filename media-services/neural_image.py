"""Optional research-only CPU ONNX inference, legacy 32x32 or reviewed 224x224 transfer models."""
import hashlib
import json
import math
import os
import re
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image,ImageOps

from transfer_features import IMAGE_ARCH,PREPROCESS,image_tensor,SHAPES

def sha(raw):return hashlib.sha256(raw).hexdigest()

def gate(m):
    keys=("tp","tn","fp","fn","abstainedPositive","abstainedNegative")
    if any(type(m[k]) is not int or m[k]<0 for k in keys):return False
    pos=m["tp"]+m["fn"]+m["abstainedPositive"];neg=m["tn"]+m["fp"]+m["abstainedNegative"]
    return min(pos,neg)>=50 and m["tp"]/pos>=.7 and m["tn"]/neg>=.7

@lru_cache(maxsize=1)
def load(root,version):
    import onnxruntime as ort
    folder=Path(root)/version
    p=folder/"metadata.json";g=folder/"image.onnx"
    if p.stat().st_size>65536 or not 0<g.stat().st_size<=80*1024*1024:raise ValueError("Model limit")
    raw=p.read_bytes();meta=json.loads(raw)
    if sha(raw)!=version or meta.get("schema")!=1 or meta.get("task")!="image_generated" or (meta.get("architecture"),meta.get("preprocessVersion")) not in (("resnet18-small-stem","media-neural-v1"),(IMAGE_ARCH,PREPROCESS)) or meta.get("researchOnly") is not True or meta.get("fixture") is not False:raise ValueError("Model schema")
    if not all(gate(meta[k]) for k in ("validation","test","independent")) or not 0<=meta["maxLogitError"]<=.001:raise ValueError("Research gate")
    if not all(isinstance(meta.get(k),str) and meta[k].strip() for k in ("externalDataset","externalLicense")):raise ValueError("Missing provenance")
    low,high=meta["thresholds"]
    if not 0<low<high<1:raise ValueError("Thresholds")
    data=g.read_bytes()
    if sha(data)!=meta["graphSha256"]:raise ValueError("Graph hash")
    opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
    session=ort.InferenceSession(data,sess_options=opts,providers=["CPUExecutionProvider"])
    if len(session.get_inputs())!=1 or session.get_inputs()[0].name!="image" or session.get_inputs()[0].shape!=SHAPES.get(meta["architecture"],[1,3,32,32]) or session.get_inputs()[0].type!="tensor(float)":raise ValueError("Input schema")
    return meta,session

def assess(path):
    if os.environ.get("MEDIA_NEURAL_IMAGE_ENABLED")!="1":return None
    root=Path(os.environ.get("MEDIA_AUTH_MODELS","/auth-models"))/"neural-image"
    pointer=root/"image-neural.active"
    if not pointer.is_file():return None
    if pointer.stat().st_size>128:raise ValueError("Pointer size")
    version=pointer.read_text().strip()
    if not re.fullmatch("[a-f0-9]{64}",version):raise ValueError("Invalid version")
    meta,session=load(str(root),version)
    result={"task":"image_generated","modelVersion":version,"status":"INCONCLUSIVE","score":None}
    if meta["architecture"]==IMAGE_ARCH:
        try:x=image_tensor(path)[None]
        except ValueError:return result
    else:
        with Image.open(path) as im:
            if im.format not in ("PNG","JPEG") or im.size!=(32,32) or getattr(im,"n_frames",1)!=1:return result
            im=ImageOps.exif_transpose(im).convert("RGB").resize((32,32),Image.Resampling.BILINEAR)
            x=np.ascontiguousarray(np.asarray(im,dtype=np.float32).transpose(2,0,1)/127.5-1.)[None]
    z=float(session.run(["logit"],{"image":x})[0].item())
    if not math.isfinite(z):raise ValueError("Nonfinite score")
    s=1/(1+math.exp(-max(-40,min(40,z))))
    low,high=meta["thresholds"]
    result["score"]=round(s,6)
    if s>=high:result["status"]="MANIPULATION_SIGNALS"
    elif s<=low:result["status"]="LIMITED_SIGNALS"
    return result
