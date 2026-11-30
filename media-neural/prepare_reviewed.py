"""Build reproducible local research subsets from reviewed inventory or official layouts."""
import argparse,csv,hashlib,json,shutil,subprocess,tempfile,wave
from collections import Counter,defaultdict
from pathlib import Path
from PIL import Image,ImageOps
import numpy as np
MAX_BYTES=8*1024*1024
Image.MAX_IMAGE_PIXELS=12_000_000
EXT={"image_generated":{".jpg",".jpeg",".png"},"face_manipulation":{".jpg",".jpeg",".png"},
     "synthetic_voice":{".wav",".flac",".mp3"},"video_manipulation":{".mp4"}}

def sha(raw):return hashlib.sha256(raw).hexdigest()
def rank(seed,r):return sha((str(seed)+":"+r["path"]).encode())

def inventory(a):
    if a.layout=="genimage":
        if a.task!="image_generated" or a.mode!="external":raise ValueError("GenImage adapter is external image only")
        # Point root at ONE reviewed generator directory, not the full dataset.
        for folder,label in (("nature",0),("ai",1)):
            base=a.root/"val"/folder
            if not base.is_dir():raise ValueError("Missing official val/"+folder)
            for p in sorted(base.rglob("*")):
                if p.is_file() and p.suffix.lower() in EXT[a.task]:
                    rel=p.relative_to(a.root).as_posix()
                    yield dict(path=rel,label=label,group="genimage:"+a.root.name+":"+rel,split="test")
        return
    if a.layout=="wild":
        if a.task!="synthetic_voice" or a.mode!="external":raise ValueError("In-the-Wild adapter is external voice only")
        if not a.inventory:raise ValueError("Supply official meta.csv")
        with a.inventory.open(encoding="utf-8-sig",newline="") as file:
            reader=csv.DictReader(file)
            if not {"file","speaker","label"}.issubset(reader.fieldnames or []):raise ValueError("Expected file,speaker,label from official metadata")
            for r in reader:
                labels={"bona-fide":0,"bonafide":0,"spoof":1}
                label=r["label"].strip().lower()
                if label not in labels:raise ValueError("Unrecognized official audio label: "+label)
                yield dict(path=r["file"],label=labels[label],group="itw:"+r["speaker"].strip(),split="test")
        return
    if not a.inventory:raise ValueError("Reviewed CSV required")
    with a.inventory.open(encoding="utf-8-sig",newline="") as file:
        reader=csv.DictReader(file)
        if not {"path","label","group","split"}.issubset(reader.fieldnames or []):raise ValueError("Missing inventory columns")
        yield from reader

def prepare_sample(p,dest,task):
    if task in ("image_generated","face_manipulation"):
        size=32 if task=="image_generated" else 128
        with Image.open(p) as im:
            if im.format not in ("JPEG","PNG") or getattr(im,"n_frames",1)!=1 or im.width*im.height>12_000_000:raise ValueError("Invalid image")
            # Face inventory must contain reviewed face crops, not uncropped photos.
            im=ImageOps.exif_transpose(im).convert("RGB").resize((size,size),Image.Resampling.BILINEAR)
            im.save(dest,format="PNG")
            return sha(im.tobytes())
    if task=="synthetic_voice":
        fmt={".wav":"wav",".flac":"flac",".mp3":"mp3"}[p.suffix.lower()]
        cmd=["ffmpeg","-nostdin","-v","error","-threads","1","-protocol_whitelist","file,pipe","-f",fmt,"-i",str(p),"-map","0:a:0","-t","5","-ac","1","-ar","16000","-f","s16le","pipe:1"]
        raw=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=15,check=True).stdout
        if not 32000<=len(raw)<=160000 or len(raw)%2:raise ValueError("Unsupported audio duration")
        x=np.frombuffer(raw,dtype="<i2").astype(np.float32)/32768
        if np.sqrt(np.mean(x*x))<.003:raise ValueError("Silent audio")
        with wave.open(str(dest),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(raw)
        return sha(raw)
    # Only already-reviewed bounded clips; do not silently trim/change labels.
    opts=["-protocol_whitelist","file,pipe","-f","mov","-enable_drefs","0","-use_absolute_path","0"]
    info=json.loads(subprocess.check_output(["ffprobe","-v","error",*opts,"-show_entries","format=duration:stream=codec_type,width,height","-of","json",str(p)],timeout=8))
    streams=[s for s in info.get("streams",[]) if s.get("codec_type")=="video"]
    if not 1<=float(info["format"]["duration"])<=10 or not streams or not 0<streams[0]["width"]*streams[0]["height"]<=12_000_000:raise ValueError("Expected reviewed 1–10 second MP4 clip")
    shutil.copyfile(p,dest)
    return sha(dest.read_bytes())

def prepare(a):
    if a.output.exists():raise FileExistsError("Choose a new output directory")
    if not a.dataset.strip() or not a.license.strip():raise ValueError("Dataset and license required")
    splits=("test",) if a.mode=="external" else ("train","validation","test")
    a.root=a.root.resolve()
    if not a.root.is_dir():raise ValueError("Source directory missing")
    groups={};seen=set();buckets=defaultdict(list)
    for i,row in enumerate(inventory(a)):
        if i>=300000:raise ValueError("Inventory limit")
        r={k:str(row[k]).strip() for k in ("path","label","group","split")}
        p=(a.root/r["path"]).resolve()
        if r["split"] not in splits or r["label"] not in ("0","1") or not r["group"]:raise ValueError("Invalid reviewed inventory")
        if not p.is_relative_to(a.root) or p.suffix.lower() not in EXT[a.task] or not p.is_file():raise ValueError("Invalid sample path")
        if groups.setdefault(r["group"],r["split"])!=r["split"]:raise ValueError("Group overlap")
        if p in seen:raise ValueError("Duplicate source path")
        seen.add(p);r["path"]=p.relative_to(a.root).as_posix()
        buckets[(r["split"],r["label"])].append(r)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    chosen=[];hashes=set();excluded=Counter()
    suffix={"image_generated":"png","face_manipulation":"png","synthetic_voice":"wav","video_manipulation":"mp4"}[a.task]
    with tempfile.TemporaryDirectory(dir=a.output.parent) as tmp:
        stage=Path(tmp)/"prepared";stage.mkdir()
        for split in splits:
            for label in ("0","1"):
                n=0
                for r in sorted(buckets[(split,label)],key=lambda r:rank(a.seed,r)):
                    source=a.root/r["path"]
                    if not 0<source.stat().st_size<=MAX_BYTES:
                        excluded[f"{split}/{label}/size"]+=1;continue
                    temp=stage/("sample."+suffix)
                    try:identity=prepare_sample(source,temp,a.task)
                    except (ValueError,OSError,subprocess.SubprocessError):
                        temp.unlink(missing_ok=True);excluded[f"{split}/{label}/unsupported"]+=1;continue
                    if identity in hashes:
                        temp.unlink();excluded[f"{split}/{label}/duplicate"]+=1;continue
                    hashes.add(identity);rel=f"{split}/{label}/{identity}.{suffix}"
                    dest=stage/rel;dest.parent.mkdir(parents=True,exist_ok=True);temp.rename(dest)
                    chosen.append(dict(r,path=rel));n+=1
                    if n==a.per_class:break
                if n!=a.per_class:raise ValueError(f"{split}/{label}: only {n} eligible samples; need {a.per_class}")
        manifest=stage/"manifest.csv"
        with manifest.open("w",newline="",encoding="utf-8") as file:
            w=csv.DictWriter(file,fieldnames=["path","label","group","split"]);w.writeheader();w.writerows(chosen)
        meta=dict(dataset=a.dataset,license=a.license,seed=a.seed,fixture=False,layout=a.layout,mode=a.mode,task=a.task,
                  rows=len(chosen),excluded=dict(excluded),manifestSha256=sha(manifest.read_bytes()),
                  limitations="Operator-reviewed labels and source identity groups required. Exact normalized duplicate checks only; exclusions limit population coverage. GenImage path groups are not verified source identities.")
        (stage/"manifest.provenance.json").write_text(json.dumps(meta,indent=2)+"\n")
        stage.rename(a.output)
    print(json.dumps(meta,indent=2))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--task",choices=EXT,required=True);p.add_argument("--mode",choices=("external","train"),required=True)
    p.add_argument("--layout",choices=("inventory","genimage","wild"),default="inventory")
    for k in ("root","inventory","output"):p.add_argument("--"+k,type=Path,required=k!="inventory")
    p.add_argument("--dataset",required=True);p.add_argument("--license",required=True)
    p.add_argument("--per-class",type=int,default=100);p.add_argument("--seed",type=int,default=42)
    p.add_argument("--license-reviewed",action="store_true",required=True)
    a=p.parse_args()
    if not 50<=a.per_class<=1500:raise ValueError("Choose 50–1500 per class")
    prepare(a)
if __name__=="__main__":main()
