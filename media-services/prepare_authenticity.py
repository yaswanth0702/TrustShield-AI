"""Prepare bounded, reproducible research manifests from locally licensed files."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

SPLITS=("train","validation","test")
MAX_BYTES=8*1024*1024
EXTENSIONS={"image_generated":{".jpg",".jpeg",".png"},"face_manipulation":{".jpg",".jpeg",".png"},
            "synthetic_voice":{".wav",".mp3"},"video_manipulation":{".mp4"}}

def rank(seed, value):
    return hashlib.sha256((str(seed)+":"+value).encode()).hexdigest()

def checked_path(root, value, extensions):
    p=(root/value).resolve()
    if not p.is_relative_to(root) or not p.is_file() or p.suffix.lower() not in extensions:
        raise ValueError("Invalid source path or file type")
    if not 0<p.stat().st_size<=MAX_BYTES:
        raise ValueError("File outside 8 MiB limit")
    return p

def select(rows, limit, seed):
    """Balanced deterministic subset; never move an official or reviewed split."""
    groups={}; paths=set(); buckets={}
    for row in rows:
        split=row["split"]; label=int(row["label"]); group=row["group"].strip()
        if split not in SPLITS or label not in (0,1) or not group:
            raise ValueError("Invalid label, split or source group")
        if group in groups and groups[group]!=split:
            raise ValueError("Source group crosses splits")
        groups[group]=split
        if row["path"] in paths:raise ValueError("Repeated path")
        paths.add(row["path"])
        buckets.setdefault((split,label),[]).append(row)
    selected=[]
    for split in SPLITS:
        for label in (0,1):
            bucket=buckets.get((split,label),[])
            if len(bucket)<limit:raise ValueError(f"{split}/{label}: need {limit}, found {len(bucket)}")
            selected.extend(sorted(bucket,key=lambda row:(rank(seed,row["path"]),row["path"]))[:limit])
    return selected

def write_manifest(path, rows, dataset, seed):
    if path.exists() or path.with_suffix(".provenance.json").exists():
        raise FileExistsError("Output already exists; use a new versioned path")
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=["path","label","group","split"]);w.writeheader()
        w.writerows({k:r[k] for k in w.fieldnames} for r in rows)
    counts=Counter((r["split"],int(r["label"])) for r in rows)
    meta={"dataset":dataset,"seed":seed,"rows":len(rows),"counts":{f"{s}/{l}":v for (s,l),v in counts.items()},
          "manifestSha256":hashlib.sha256(path.read_bytes()).hexdigest(),
          "limitations":"Labels and identity/source groups require independent review; exact duplicate checks are not near-duplicate checks."}
    path.with_suffix(".provenance.json").write_text(json.dumps(meta,indent=2)+"\n")
    print(json.dumps(meta,indent=2))

def check_duplicates(root, rows):
    seen=set()
    for row in rows:
        sha=hashlib.sha256((root/row["path"]).read_bytes()).hexdigest()
        if sha in seen:raise ValueError("Duplicate file bytes in selected subset")
        seen.add(sha)

def grouped(root, source, output, task, limit, seed, dataset):
    """CSV must contain reviewed paths, labels, source/identity groups, and splits."""
    if source.stat().st_size>32*1024*1024:raise ValueError("Source manifest exceeds limit")
    with source.open(newline="",encoding="utf-8") as f:
        reader=csv.DictReader(f)
        if not {"path","label","group","split"}.issubset(reader.fieldnames or []):raise ValueError("Missing CSV columns")
        rows=list(reader)
    for row in rows:
        path=checked_path(root,row["path"],EXTENSIONS[task])
        row["path"]=path.relative_to(root).as_posix()
    subset=select(rows,limit,seed)
    check_duplicates(root,subset)
    write_manifest(output,subset,dataset,seed)

def asvspoof(root, la, output, limit, seed):
    """Use official LA speaker IDs and train/dev/eval protocols, not random utterance splits."""
    la=la.resolve()
    if not la.is_relative_to(root):raise ValueError("LA folder must be under dataset root")
    protocols=la/"ASVspoof2019_LA_cm_protocols"
    rows=[]
    for official,split,suffix in (("train","train","trn"),("dev","validation","trl"),("eval","test","trl")):
        protocol=protocols/f"ASVspoof2019.LA.cm.{official}.{suffix}.txt"
        for line in protocol.read_text().splitlines():
            parts=line.split()
            if len(parts)!=5:raise ValueError("Unexpected official protocol row")
            speaker,utterance,_,attack,label=parts
            if not re.fullmatch(r"[A-Za-z0-9_-]+",speaker) or not re.fullmatch(r"[A-Za-z0-9_-]+",utterance):
                raise ValueError("Invalid official identifier")
            if label not in ("bonafide","spoof"):raise ValueError("Unexpected protocol label")
            src=(la/f"ASVspoof2019_LA_{official}"/"flac"/(utterance+".flac")).resolve()
            if not src.is_relative_to(la) or not src.is_file():raise ValueError("Missing official FLAC")
            rows.append(dict(path=src.relative_to(root).as_posix(),label=int(label=="spoof"),group=speaker,split=split,
                             output=utterance+".wav",attack=attack))
    chosen=select(rows,limit,seed)
    target=output.parent/(output.stem+"-wav")
    if output.exists() or output.with_suffix(".provenance.json").exists() or target.exists():
        raise FileExistsError("Choose a fresh manifest version")
    output.parent.mkdir(parents=True,exist_ok=True)
    if not output.parent.resolve().is_relative_to(root):raise ValueError("Output must be inside dataset root")
    # Build privately, then rename. Preserve official speaker groups and the first-five-second runtime policy.
    with TemporaryDirectory(dir=output.parent) as tmp:
        tmp=Path(tmp)
        for row in chosen:
            dest=tmp/row["output"]
            if dest.exists():raise ValueError("Repeated utterance ID")
            subprocess.run(["ffmpeg","-nostdin","-v","error","-protocol_whitelist","file,pipe","-f","flac",
                            "-i",str(root/row["path"]),"-map","0:a:0","-t","5","-ac","1","-ar","16000",
                            "-c:a","pcm_s16le",str(dest)],check=True,timeout=15)
            if not 32044<=dest.stat().st_size<=MAX_BYTES:raise ValueError("Audio outside supported sample duration")
        target.mkdir()
        try:
            for row in chosen:
                (tmp/row["output"]).rename(target/row["output"])
                row["path"]=(target/row["output"]).relative_to(root).as_posix()
            check_duplicates(root,chosen)
            write_manifest(output,chosen,"ASVspoof2019-LA official protocols; balanced local subset",seed)
        except Exception:
            for p in target.iterdir():p.unlink()
            target.rmdir()
            raise

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",required=True,type=Path);p.add_argument("--output",required=True,type=Path)
    p.add_argument("--per-class",type=int,default=100);p.add_argument("--seed",type=int,default=42)
    p.add_argument("--license-reviewed",action="store_true",required=True)
    modes=p.add_subparsers(dest="mode",required=True)
    g=modes.add_parser("grouped");g.add_argument("--source",required=True,type=Path);g.add_argument("--task",choices=EXTENSIONS,required=True);g.add_argument("--dataset",required=True)
    a=modes.add_parser("asvspoof");a.add_argument("--la",required=True,type=Path)
    args=p.parse_args();root=args.root.resolve();output=args.output.resolve()
    if not 50<=args.per_class<=1500:raise ValueError("Choose 50–1500 samples per class per split")
    if not root.is_dir():raise ValueError("Dataset root missing")
    if args.mode=="grouped":grouped(root,args.source,output,args.task,args.per_class,args.seed,args.dataset)
    else:asvspoof(root,args.la,output,args.per_class,args.seed)
if __name__=="__main__":main()
