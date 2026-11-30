"""Opt-in local research voice inference; only normalized WAV is in scope."""
import hashlib
import json
import math
import os
import re
import wave
from functools import lru_cache
from pathlib import Path
import numpy as np
from voice_features import features,apply
from neural_image import gate,sha

def pcm(path):
    with wave.open(str(path),"rb") as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())!=(1,2,16000,"NONE"):
            raise ValueError("OUT_OF_DOMAIN_AUDIO")
        return w.readframes(80000)

def validate(meta):
    if (meta.get("schema"),meta.get("task"),meta.get("architecture"),meta.get("preprocessVersion"))!=(1,"synthetic_voice","lfcc-logmel-residual-v2","media-neural-voice-v2"):
        raise ValueError("Model schema")
    if meta.get("fixture") is not False or meta.get("researchOnly") is not True:
        raise ValueError("Model review status")
    if not all(gate(meta[k]) for k in ("validation","test","independent")) or not 0<=meta["maxLogitError"]<=.001:
        raise ValueError("Research gate")
    low,high=meta["thresholds"]
    if not 0<low<high<1:raise ValueError("Thresholds")
    apply(.5,meta["calibration"])
    if not all(isinstance(meta.get(k),str) and meta[k].strip() for k in ("externalDataset","externalLicense")):
        raise ValueError("Missing provenance")

@lru_cache(maxsize=1)
def load(root,version):
    import onnxruntime as ort
    folder=Path(root)/version;p=folder/"metadata.json";g=folder/"voice.onnx"
    if not 0<p.stat().st_size<=65536 or not 0<g.stat().st_size<=80*1024*1024:raise ValueError("Model limit")
    raw=p.read_bytes();meta=json.loads(raw)
    if sha(raw)!=version:raise ValueError("Metadata hash")
    validate(meta)
    graph=g.read_bytes()
    if sha(graph)!=meta["graphSha256"]:raise ValueError("Graph hash")
    opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
    session=ort.InferenceSession(graph,sess_options=opts,providers=["CPUExecutionProvider"])
    inputs=session.get_inputs()
    if len(inputs)!=1 or inputs[0].name!="audio" or inputs[0].shape!=[1,2,64,512] or inputs[0].type!="tensor(float)":raise ValueError("Input schema")
    return meta,session

def assess(path,report):
    if os.environ.get("MEDIA_NEURAL_VOICE_ENABLED")!="1":return None
    root=Path(os.environ.get("MEDIA_AUTH_MODELS","/auth-models"))/"neural-voice"
    pointer=root/"voice-neural.active"
    if not pointer.is_file():return None
    if pointer.stat().st_size>128:raise ValueError("Pointer size")
    version=pointer.read_text().strip()
    if not re.fullmatch("[a-f0-9]{64}",version):raise ValueError("Invalid version")
    meta,session=load(str(root),version)
    result={"task":"synthetic_voice","modelVersion":version,"status":"INCONCLUSIVE","score":None}
    if report.get("format")!="WAV":return result
    try:x=features(pcm(path))
    except (ValueError,wave.Error,EOFError):return result
    z=float(session.run(["logit"],{"audio":x[None]})[0].item())
    if not math.isfinite(z):raise ValueError("Nonfinite score")
    s=float(apply(1/(1+math.exp(-max(-40,min(40,z)))),meta["calibration"]))
    low,high=meta["thresholds"]
    result["score"]=round(s,6)
    if s>=high:result["status"]="MANIPULATION_SIGNALS"
    elif s<=low:result["status"]="LIMITED_SIGNALS"
    return result
