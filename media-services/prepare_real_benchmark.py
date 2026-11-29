"""Prepare small real benchmark subsets directly from local ZIP archives.

Never extracts the entire archive. Outputs only selected media under a fresh
directory. Dataset access/terms must have been reviewed by the operator.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import tempfile
import wave
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image
from authenticity import audio_vector
from prepare_authenticity import rank, write_manifest

MAX_MEMBER = 8 * 1024 * 1024
ASV_MD5 = "30c98f11d8b2bc21f2c257bfd78bb5c5"
PARTS = ("train", "validation", "test")

def archive_hash(path, algorithm):
    h = hashlib.new(algorithm)
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

def read_member(z, name, limit=MAX_MEMBER):
    item = z.getinfo(name)
    if not 0 < item.file_size <= limit or item.is_dir():
        raise ValueError("Archive member outside limit")
    with z.open(item) as f:
        raw = f.read(limit+1)
    if len(raw) != item.file_size or len(raw)>limit:
        raise ValueError("Unexpected archive member length")
    return raw

def cifake_rows(names):
    buckets = defaultdict(list)
    for name in names:
        m = re.fullmatch(r"(?:[^/]+/)*(train|test)/(REAL|FAKE)/([^/]+\.(?:jpg|jpeg|png))", name, re.I)
        if not m: continue
        partition,label,_ = m.groups()
        buckets[(partition.lower(),int(label.upper()=="FAKE"))].append(
            {"source":name,"label":int(label.upper()=="FAKE")})
    return buckets

def asv_rows(z):
    names=z.namelist()
    if len(names)!=len(set(names)):
        raise ValueError("Duplicate archive member names")
    by_suffix={}
    for official,part,suffix in (("train","train","trn"),("dev","validation","trl"),("eval","test","trl")):
        filename=f"ASVspoof2019.LA.cm.{official}.{suffix}.txt"
        matches=[n for n in names if n.endswith("/"+filename) or n==filename]
        if len(matches)!=1:raise ValueError("Missing or ambiguous official protocol: "+filename)
        by_suffix[part]=(official,matches[0])
    lookup=set(names); groups={}; utterances=set(); buckets=defaultdict(list)
    for part,(official,protocol) in by_suffix.items():
        prefix=protocol.rsplit("ASVspoof2019_LA_cm_protocols/",1)[0]
        for line in read_member(z,protocol,16*1024*1024).decode("utf-8").splitlines():
            fields=line.split()
            if len(fields)!=5:raise ValueError("Invalid protocol")
            speaker,utterance,_,attack,label=fields
            if not re.fullmatch(r"LA_[0-9]+",speaker) or not re.fullmatch(r"LA_[TDE]_[0-9]+",utterance):
                raise ValueError("Unexpected protocol identifier")
            if label not in ("bonafide","spoof") or utterance in utterances:raise ValueError("Invalid or repeated label/utterance")
            utterances.add(utterance)
            if groups.setdefault(speaker,part)!=part:raise ValueError("Speaker overlap")
            source=prefix+f"ASVspoof2019_LA_{official}/flac/{utterance}.flac"
            if source not in lookup:raise ValueError("Missing audio member")
            buckets[(part,int(label=="spoof"))].append({"source":source,"label":int(label=="spoof"),"group":speaker,"attack":attack})
    return buckets

def normalize_image(raw):
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ("PNG","JPEG") or im.size!=(32,32):
            raise ValueError("Unexpected CIFAKE image dimensions or format")
        rgb=im.convert("RGB")
        identity=hashlib.sha256(rgb.tobytes()).hexdigest()
        out=io.BytesIO();rgb.save(out,format="PNG")
        return out.getvalue(),identity

def normalize_audio(raw):
    if not raw.startswith(b"fLaC"):raise ValueError("Not FLAC")
    p=subprocess.run(["ffmpeg","-nostdin","-v","error","-protocol_whitelist","file,pipe","-f","flac","-i","pipe:0",
                      "-map","0:a:0","-t","5","-ac","1","-ar","16000","-f","s16le","pipe:1"],
                     input=raw,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=10,check=True)
    pcm=p.stdout
    if len(pcm)>160000 or len(pcm)%2:raise ValueError("Invalid audio length")
    try:audio_vector(pcm)
    except ValueError:return None,None
    out=io.BytesIO()
    with wave.open(out,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(pcm)
    return out.getvalue(),hashlib.sha256(pcm).hexdigest()

def prepare(archive, dest, mode, limit, seed, fixture=False):
    archive=archive.resolve();dest=dest.resolve()
    if dest.exists():raise FileExistsError("Choose a new run directory")
    if mode=="asvspoof" and not fixture and archive_hash(archive,"md5")!=ASV_MD5:
        raise ValueError("ASVspoof archive does not match the official MD5")
    sha=archive_hash(archive,"sha256")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage=Path(tmp)/"dataset";stage.mkdir()
        names=z.namelist()
        if len(names)>300000 or len(names)!=len(set(names)):raise ValueError("Archive member limit or duplicates")
        buckets=cifake_rows(names) if mode=="cifake" else asv_rows(z)
        selected=[]; seen=set(); used=set(); skipped=Counter()
        # Official test is never used to select a model. Validation comes from
        # the original CIFAKE train partition. Audio retains official splits.
        for split in PARTS:
            for label in (0,1):
                original="train" if mode=="cifake" and split=="validation" else split
                options=sorted(buckets[(original,label)],key=lambda r:rank(seed,r["source"]))
                count=0
                for row in options:
                    if row["source"] in used:continue
                    used.add(row["source"])
                    raw=read_member(z,row["source"])
                    data,identity=normalize_image(raw) if mode=="cifake" else normalize_audio(raw)
                    if identity is None:
                        skipped[f"{split}/{label}/insufficient_audio"]+=1;continue
                    if identity in seen:
                        skipped[f"{split}/{label}/exact_duplicate"]+=1;continue
                    seen.add(identity)
                    relative=f"{split}/{label}/{identity}."+("png" if mode=="cifake" else "wav")
                    target=stage/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
                    selected.append({"path":relative,"label":label,"group":row.get("group",identity),"split":split})
                    count+=1
                    if count==limit:break
                if count!=limit:raise ValueError(f"Insufficient eligible examples: {split}/{label} ({count}/{limit})")
        dataset="CIFAKE official train/test, local validation split" if mode=="cifake" else "ASVspoof 2019 LA official speaker splits"
        write_manifest(stage/"manifest.csv",selected,dataset,seed)
        meta=json.loads((stage/"manifest.provenance.json").read_text())
        meta.update(archiveSha256=sha,fixture=fixture,excluded=dict(skipped),mode=mode,
                    limitations="CIFAKE has no verified source identities; exact normalized pixel deduplication is not near-duplicate/source isolation. ASVspoof subset excludes short/silent audio and repeated normalized PCM; results are conditional on that selection.")
        (stage/"manifest.provenance.json").write_text(json.dumps(meta,indent=2)+"\n")
        stage.rename(dest)
        print(json.dumps(meta,indent=2))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("cifake","asvspoof"));p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--per-class",type=int,default=100)
    p.add_argument("--seed",type=int,default=42);p.add_argument("--license-reviewed",action="store_true",required=True)
    a=p.parse_args()
    if not 50<=a.per_class<=1500:raise ValueError("Choose 50–1500 per class per split")
    prepare(a.archive,a.output,a.mode,a.per_class,a.seed)
if __name__=="__main__":main()
