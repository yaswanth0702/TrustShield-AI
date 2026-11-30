"""Offline preprocessing for reviewed research datasets, not public uploads."""
import csv
import hashlib
import io
import json
import subprocess
from pathlib import Path
import wave
import sys,random
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'media-services'))
import numpy as np
from PIL import Image, ImageOps
import torch
from torch.utils.data import Dataset
from models import VIDEO_FRAMES

MAX_BYTES=8*1024*1024
MAX_PIXELS=12_000_000
SPLITS=("train","validation","test")
EXT={"image_generated":{".png",".jpg",".jpeg"},"face_manipulation":{".png",".jpg",".jpeg"},
     "synthetic_voice":{".wav",".mp3",".flac"},"video_manipulation":{".mp4"}}
Image.MAX_IMAGE_PIXELS=MAX_PIXELS

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def manifest(root, path, task, fixture=False):
    root=root.resolve()
    if path.stat().st_size>16*1024*1024:raise ValueError("Manifest too large")
    raw=path.read_bytes()
    provenance=path.with_suffix(".provenance.json")
    meta=json.loads(provenance.read_text()) if provenance.is_file() else {}
    if meta.get("fixture") and not fixture:raise ValueError("Fixture cannot train a real candidate")
    if meta.get("manifestSha256") and meta["manifestSha256"]!=sha(raw):raise ValueError("Manifest hash mismatch")
    rows={s:[] for s in SPLITS}; groups={}; seen=set(); datahash=hashlib.sha256()
    for row in csv.DictReader(raw.decode("utf-8").splitlines()):
        if sum(map(len,rows.values()))>=10000:raise ValueError("Local limit 10000 rows")
        split=row["split"]; label=int(row["label"]); group=row["group"].strip()
        p=(root/row["path"]).resolve()
        if split not in rows or label not in (0,1) or not group:raise ValueError("Invalid manifest row")
        if groups.setdefault(group,split)!=split:raise ValueError("Group leakage")
        if not p.is_relative_to(root) or p.suffix.lower() not in EXT[task] or not p.is_file() or not 0<p.stat().st_size<=MAX_BYTES:
            raise ValueError("Invalid dataset path or size")
        digest=sha(p.read_bytes())
        if digest in seen:raise ValueError("Duplicate media bytes")
        seen.add(digest);datahash.update(bytes.fromhex(digest))
        rows[split].append((p,label))
    for split,items in rows.items():
        counts=[sum(y==k for _,y in items) for k in (0,1)]
        if min(counts)<(2 if fixture else 50):raise ValueError("Insufficient examples in "+split)
    return rows,{"manifestSha256":sha(raw),"sampleBytesSha256":datahash.hexdigest(),"source":meta}

def image_array(im,size):
    if im.width*im.height>MAX_PIXELS or getattr(im,"n_frames",1)!=1:raise ValueError("IMAGE_LIMIT")
    im=ImageOps.exif_transpose(im).convert("RGB").resize((size,size),Image.Resampling.BILINEAR)
    return np.ascontiguousarray(np.asarray(im,dtype=np.float32).transpose(2,0,1)/127.5-1.)

def image(path,size):
    with Image.open(path) as im:
        if im.format not in ("PNG","JPEG"):raise ValueError("Unexpected image type")
        return image_array(im,size)

def command(args,timeout=15,limit=2*1024*1024):
    # Only local reviewed files. Commands use explicit formats and no network protocols.
    p=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                     check=True,timeout=timeout)
    if len(p.stdout)>limit:raise ValueError("Decoder output exceeds limit")
    return p.stdout

def pcm(path):
    if path.suffix.lower()==".wav":
        with wave.open(str(path),"rb") as w:
            if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,16000,"NONE"):
                return w.readframes(80000)
    fmt={".wav":"wav",".mp3":"mp3",".flac":"flac"}[path.suffix.lower()]
    return command(["ffmpeg","-nostdin","-v","error","-threads","1","-protocol_whitelist","file,pipe",
                    "-f",fmt,"-i",str(path),"-map","0:a:0","-t","5","-ac","1","-ar","16000",
                    "-f","s16le","pipe:1"],limit=160000)

def mel_filter():
    # 64 triangular filters on a standard Mel frequency scale.
    hz=np.linspace(0,8000,257)
    mel=lambda x:2595*np.log10(1+x/700)
    points=700*(10**(np.linspace(mel(20),mel(8000),66)/2595)-1)
    return np.stack([np.maximum(0,np.minimum((hz-a)/(b-a),(c-hz)/(c-b))) for a,b,c in zip(points,points[1:],points[2:])]).astype(np.float32)

MEL=mel_filter()
def logmel(raw):
    x=np.frombuffer(raw,dtype="<i2").astype(np.float32)/32768
    x=x[:80000]
    if len(x)<16000 or np.sqrt(np.mean(x*x))<.003:raise ValueError("INSUFFICIENT_AUDIO")
    # Pad at the end, rather than repeating speech. Fixed 5 s input.
    x=np.pad(x,(0,80000-len(x)))
    frames=np.lib.stride_tricks.sliding_window_view(x,400)[::160]
    power=(np.abs(np.fft.rfft(frames*np.hanning(400),n=512,axis=1))**2).astype(np.float32)
    spec=np.log(np.maximum(MEL@power.T,1e-6))
    spec=(spec-spec.mean())/max(float(spec.std()),1e-5)
    # Pad to a multiple of the pooling stride for Apple MPS adaptive pooling.
    spec=np.pad(np.clip(spec,-6,6),((0,0),(0,512-spec.shape[1])))
    return np.ascontiguousarray(spec[None].astype(np.float32))

def video(path):
    opts=["-protocol_whitelist","file,pipe","-f","mov","-enable_drefs","0","-use_absolute_path","0"]
    raw=command(["ffprobe","-v","error",*opts,"-show_entries","format=duration:stream=codec_type,width,height","-of","json",str(path)],limit=65536)
    meta=json.loads(raw)
    duration=float(meta["format"]["duration"])
    streams=[s for s in meta.get("streams",[]) if s.get("codec_type")=="video"]
    if not 1<=duration<=120 or not streams or streams[0]["width"]*streams[0]["height"]>MAX_PIXELS:raise ValueError("Unsupported video")
    frames=[]
    for t in np.linspace(.05,.85,VIDEO_FRAMES)*duration:
        raw=command(["ffmpeg","-nostdin","-v","error","-threads","1",*opts,"-ss",str(t),"-i",str(path),
                     "-map","0:v:0","-frames:v","1","-vf","scale=64:64","-threads","1",
                     "-f","image2pipe","-vcodec","png","pipe:1"],timeout=8,limit=65536)
        with Image.open(io.BytesIO(raw)) as im:frames.append(image_array(im,64))
    return np.stack(frames)

def features(path,task):
    if task=="image_generated":return image(path,32)
    if task=="face_manipulation":return image(path,128)
    if task=="synthetic_voice":return logmel(pcm(path))
    if task=="video_manipulation":return video(path)
    raise ValueError("Unknown task")

class MediaDataset(Dataset):
    def __init__(self,rows,task,augment=False,architecture=None):
        self.rows=rows;self.task=task;self.augment=augment;self.architecture=architecture
    def __len__(self):return len(self.rows)
    def __getitem__(self,index):
        path,label=self.rows[index]
        if self.architecture in ('efficientnet-b0-highpass-v3','resnet18-face-lstm-v2'):
            from transfer_features import tensor
            x=torch.from_numpy(tensor(path,self.architecture,random if self.augment else None))
            return x,torch.tensor(label,dtype=torch.float32)
        if self.architecture=='lfcc-logmel-residual-v2':
            from voice_v2 import features as voice_features
            x=torch.from_numpy(voice_features(pcm(path),self.augment))
        else:
            x=torch.from_numpy(features(path,self.task))
        if self.augment and self.task!="synthetic_voice" and torch.rand(()).item()<.5:
            x=x.flip(-1) # Same horizontal flip across all frames.
        return x,torch.tensor(label,dtype=torch.float32)
