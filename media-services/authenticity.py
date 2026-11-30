"""Experimental CPU-only authenticity baselines. JSON weights, no executable deserialization."""
import hashlib
import io
import json
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

VERSION = "spectral-baseline-v1"
TASKS = {"image_generated": 16, "face_manipulation": 16, "synthetic_voice": 24, "video_manipulation": 34}
MAX_ARTIFACT = 65536

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def image_vector(image):
    image = ImageOps.exif_transpose(image).convert("RGB").resize((128,128))
    rgb = np.asarray(image, dtype=np.float64) / 255
    gray = rgb.mean(axis=2)
    dx, dy = np.diff(gray, axis=1), np.diff(gray, axis=0)
    power = np.abs(np.fft.rfft2(gray-gray.mean()))**2
    yy = np.fft.fftfreq(128)[:,None]
    xx = np.fft.rfftfreq(128)[None,:]
    radius = np.sqrt(xx*xx+yy*yy)
    total = power.sum()+1e-12
    bands = [power[(radius>=a)&(radius<b)].sum()/total for a,b in [(0,.08),(.08,.2),(.2,.35),(.35,1)]]
    return np.array([*rgb.mean((0,1)),*rgb.std((0,1)),np.abs(dx).mean(),np.abs(dy).mean(),
                     dx.std(),dy.std(),*bands, np.abs(np.diff(gray, n=2,axis=0)).mean(),
                     np.abs(np.diff(gray,n=2,axis=1)).mean()],dtype=np.float64)

def audio_vector(pcm):
    x=np.frombuffer(pcm,dtype="<i2").astype(np.float64)/32768
    if len(x)<16000 or np.sqrt(np.mean(x*x))<.003:
        raise ValueError("INSUFFICIENT_AUDIO")
    n=400; hop=160
    frames=np.lib.stride_tricks.sliding_window_view(x,n)[::hop]
    power=np.abs(np.fft.rfft(frames*np.hanning(n),axis=1))**2
    bands=np.array([np.log1p(a.mean(axis=1)) for a in np.array_split(power,10,axis=1)])
    zcr=(np.signbit(frames[:,1:])!=np.signbit(frames[:,:-1])).mean(axis=1)
    rms=np.sqrt(np.mean(frames*frames,axis=1))
    return np.array([*bands.mean(axis=1),*bands.std(axis=1),zcr.mean(),zcr.std(),rms.mean(),rms.std()])

def media_vector(path, task, report):
    from inspect_media import run, MAX_PIXELS
    kind=report["format"]
    if task in {"image_generated","face_manipulation"}:
        if kind not in {"PNG","JPEG"}: raise ValueError("WRONG_FORMAT")
        with Image.open(path) as im:
            if im.width*im.height>MAX_PIXELS: raise ValueError("IMAGE_LIMIT")
            return image_vector(im)
    fmt={"WAV":"wav","MP3":"mp3","MP4":"mov"}.get(kind)
    if not fmt: raise ValueError("WRONG_FORMAT")
    opts=["-protocol_whitelist","file,pipe","-f",fmt]
    if kind=="MP4": opts+=["-enable_drefs","0","-use_absolute_path","0"]
    base=["ffmpeg","-nostdin","-v","error","-threads","1",*opts,"-i",str(path)]
    if task=="synthetic_voice":
        if not report.get("audioSampleSeconds"): raise ValueError("NO_AUDIO")
        pcm=run([*base,"-map","0:a:0","-t","5","-vn","-ac","1","-ar","16000","-f","s16le","pipe:1"])
        return audio_vector(pcm)
    if task=="video_manipulation":
        duration=report.get("durationSeconds",0)
        if kind!="MP4" or duration<1 or not report.get("videoFramesSampled"): raise ValueError("INSUFFICIENT_VIDEO")
        vectors=[]; images=[]
        for t in (0,duration*.4,duration*.75):
            raw=run(["ffmpeg","-nostdin","-v","error","-threads","1",*opts,"-ss",str(t),"-i",str(path),
                     "-map","0:v:0","-frames:v","1","-vf","scale=128:128","-threads","1","-f","image2pipe","-vcodec","png","pipe:1"],timeout=4)
            with Image.open(io.BytesIO(raw)) as im:
                vectors.append(image_vector(im))
                images.append(np.asarray(im.convert("RGB"),dtype=np.float64)/255)
        v=np.stack(vectors); delta=np.abs(np.diff(np.stack(images),axis=0)).mean(axis=(1,2,3))
        return np.array([*v.mean(axis=0),*v.std(axis=0),delta.mean(),delta.std()])
    raise ValueError("UNKNOWN_TASK")

def score(model, vector):
    x=np.asarray(vector,dtype=float)
    if x.shape!=(TASKS[model["task"]],) or not np.isfinite(x).all(): raise ValueError("INVALID_FEATURES")
    x=(x-np.array(model["mean"]))/np.array(model["scale"])
    if np.max(np.abs(x))>8: return None
    logit=float(x@np.array(model["weights"])+model["bias"])
    return 1/(1+math.exp(-max(-50,min(50,logit))))

def validate(model, task):
    if model.get("schema")!=1 or model.get("task")!=task or model.get("featureVersion")!=VERSION: raise ValueError("MODEL_SCHEMA")
    if model.get("fixture") is not False or model.get("researchOnly") is not True: raise ValueError("MODEL_NOT_REVIEWED")
    for key in ("mean","scale","weights"):
        v=np.array(model[key],dtype=float)
        if v.shape!=(TASKS[task],) or not np.isfinite(v).all() or np.max(np.abs(v))>1e9: raise ValueError("MODEL_VECTOR")
        if key=="scale" and np.min(v)<1e-8: raise ValueError("MODEL_SCALE")
    if not math.isfinite(model["bias"]) or abs(model["bias"])>1e6: raise ValueError("MODEL_BIAS")
    if not 0<model["low"]<model["high"]<1: raise ValueError("MODEL_THRESHOLD")
    for key in ("validation","test"):
        m=model[key]
        if any(type(m[k]) is not int or m[k]<0 for k in ("tp","tn","fp","fn","abstainedPositive","abstainedNegative")): raise ValueError("MODEL_COUNTS")
        pos=m["tp"]+m["fn"]+m["abstainedPositive"]; neg=m["tn"]+m["fp"]+m["abstainedNegative"]
        if min(pos,neg)<50 or m["tp"]/pos<.7 or m["tn"]/neg<.7: raise ValueError("MODEL_GATE")
    if len(model.get("manifestSha256",""))!=64 or not isinstance(model.get("dataset"),str) or not model["dataset"].strip() or not isinstance(model.get("license"),str) or not model["license"].strip(): raise ValueError("MODEL_PROVENANCE")
    return model

def load(task, root=None):
    root=Path(root or os.environ.get("MEDIA_AUTH_MODELS","/auth-models"))
    path=root/(task+".active.json")
    if not path.is_file(): return None
    if path.stat().st_size>MAX_ARTIFACT: raise ValueError("MODEL_SIZE")
    raw=path.read_bytes()
    if len(raw)>MAX_ARTIFACT: raise ValueError("MODEL_SIZE")
    envelope=json.loads(raw)
    model=envelope["model"]
    canonical=json.dumps(model,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    if digest(canonical)!=envelope["sha256"]: raise ValueError("MODEL_HASH")
    validate(model,task)
    return model,envelope["sha256"]

def assess(path, report):
    kind=report["format"]
    tasks=[]
    if kind in {"PNG","JPEG"}: tasks=["image_generated","face_manipulation"]
    if report.get("audioSampleSeconds"): tasks.append("synthetic_voice")
    if kind=="MP4" and report.get("videoFramesSampled"): tasks.append("video_manipulation")
    output=[]
    for task in tasks:
        result={"task":task,"status":"MODEL_NOT_ACTIVE","modelVersion":None,"score":None}
        try:
            if task=='image_generated':
                from neural_image import assess as neural_assess
                neural=neural_assess(path)
                if neural is not None:
                    output.append(neural)
                    continue
            if task=='synthetic_voice':
                from neural_voice import assess as voice_assess
                neural=voice_assess(path,report)
                if neural is not None:
                    output.append(neural)
                    continue
            if task in ('face_manipulation','video_manipulation'):
                from neural_visual import assess as visual_assess
                neural=visual_assess(path,report,task)
                if neural is not None:
                    output.append(neural)
                    continue
            active=load(task)
            if active:
                model,version=active
                result["modelVersion"]=version
                value=score(model,media_vector(path,task,report))
                if value is None: result["status"]="INCONCLUSIVE"
                elif value>=model["high"]: result.update(status="MANIPULATION_SIGNALS",score=round(value,6))
                elif value<=model["low"]: result.update(status="LIMITED_SIGNALS",score=round(value,6))
                else: result.update(status="INCONCLUSIVE",score=round(value,6))
        except Exception:
            result.update(status="UNAVAILABLE",score=None)
        output.append(result)
    return output
