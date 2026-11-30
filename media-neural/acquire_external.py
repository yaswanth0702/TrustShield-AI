"""Local-only acquisition of bounded, reviewed external benchmark subsets."""
import argparse,csv,hashlib,io,json,os,shutil,subprocess,tempfile,zipfile
from pathlib import Path,PurePosixPath
from collections import Counter
from types import SimpleNamespace
from prepare_reviewed import prepare,rank,sha,MAX_BYTES

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"data/media-auth"
IMAGE_REPO="nebula/GenImage-arrow"
AUDIO_URL="https://huggingface.co/datasets/mueller91/In-The-Wild/resolve/main/release_in_the_wild.zip"
IMAGE_LICENSE="GenImage CC BY-NC-SA 4.0 plus upstream Dataset Terms (noncommercial research)"
AUDIO_LICENSE="In-the-Wild author dataset card CC BY-SA 4.0; original media rights and terms reviewed"

def image_rows(cache):
    from huggingface_hub import HfApi,snapshot_download
    from datasets import load_from_disk,Image
    revision=HfApi().dataset_info(IMAGE_REPO).sha
    if not revision:raise ValueError("Cannot resolve dataset revision")
    path=Path(snapshot_download(IMAGE_REPO,repo_type="dataset",revision=revision,
        allow_patterns="data/test/BigGAN/*",cache_dir=str(cache),max_workers=2))
    ds=load_from_disk(str(path/"data/test/BigGAN")).cast_column("image",Image(decode=False))
    if not {"image_path","label","generator","image"}.issubset(ds.column_names):raise ValueError("Unexpected image schema")
    info=ds.select_columns(["image_path","label","generator"])
    rows=[]
    for i,r in enumerate(info):
        if r["label"] not in (0,1) or not r["image_path"]:raise ValueError("Invalid label/path")
        rows.append(dict(path=r["image_path"],label=str(r["label"]),group="genimage:BigGAN:"+r["image_path"],split="test",index=i))
    def read(r):
        item=ds[r["index"]]["image"]
        raw=item.get("bytes")
        if not isinstance(raw,bytes):raise ValueError("Expected embedded bytes")
        # Do not follow embedded local paths.
        return raw,".jpg" if raw.startswith(b"\xff\xd8\xff") else ".png" if raw.startswith(b"\x89PNG\r\n\x1a\n") else None
    return rows,read,{"source":IMAGE_REPO,"revision":revision,"partition":"data/test/BigGAN","upstream":"https://github.com/GenImage-Dataset/GenImage"}

def fetch_audio(archive):
    archive.parent.mkdir(parents=True,exist_ok=True)
    if archive.is_file():return
    if shutil.disk_usage(archive.parent).free<10*1024**3 and not archive.with_suffix(".part").exists():
        raise ValueError("At least 10 GiB free disk recommended for audio download")
    part=archive.with_suffix(".part")
    subprocess.run(["curl","--fail","--location","--retry","3","--continue-at","-",
                    "--output",str(part),AUDIO_URL],check=True)
    with zipfile.ZipFile(part) as z:
        if not z.namelist():raise ValueError("Empty archive")
    part.rename(archive)

def voice_rows(z):
    infos=[i for i in z.infolist() if not i.is_dir()]
    if len(infos)>100000:raise ValueError("Unexpected archive member count")
    names={}
    basenames={}
    for i in infos:
        p=PurePosixPath(i.filename)
        if p.is_absolute() or ".." in p.parts or "\\" in i.filename:raise ValueError("Unsafe archive member")
        if i.filename in names:raise ValueError("Duplicate archive member")
        names[i.filename]=i
        basenames.setdefault(p.name,[]).append(i)
    meta=basenames.get("meta.csv",[])
    if len(meta)!=1 or meta[0].file_size>16*1024*1024:raise ValueError("Missing or invalid official meta.csv")
    reader=csv.DictReader(io.StringIO(z.read(meta[0]).decode("utf-8-sig")))
    if not {"file","speaker","label"}.issubset(reader.fieldnames or []):raise ValueError("Unexpected audio metadata")
    rows=[]
    for r in reader:
        labels={"bona-fide":"0","bonafide":"0","spoof":"1"}
        label=labels.get(r["label"].strip().lower());speaker=r["speaker"].strip();name=r["file"].strip()
        if label is None or not speaker or not name:raise ValueError("Unrecognized label or speaker")
        p=PurePosixPath(name)
        if p.is_absolute() or ".." in p.parts or "\\" in name:raise ValueError("Unsafe metadata path")
        member=names.get(name)
        if member is None:
            options=basenames.get(p.name,[])
            if len(options)!=1:raise ValueError("Missing or ambiguous audio member: "+name)
            member=options[0]
        rows.append(dict(path=member.filename,label=label,group="itw:"+speaker,split="test"))
    def read(r):
        info=names[r["path"]]
        ext=PurePosixPath(info.filename).suffix.lower()
        if ext not in (".wav",".flac",".mp3") or not 0<info.file_size<=MAX_BYTES:return b"",None
        return z.read(info),ext
    return rows,read

def stage(rows,read,source,task,output,per_class,license_text,seed):
    # Source ranking is deterministic and independent of predictions.
    if output.exists():raise FileExistsError("Output already exists: "+str(output))
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        root=Path(tmp);selected=[];seen=set()
        for label in ("0","1"):
            candidates=sorted((r for r in rows if r["label"]==label),key=lambda r:rank(seed,r))
            n=0
            for r in candidates:
                raw,ext=read(r)
                if not ext or not 0<len(raw)<=MAX_BYTES:continue
                digest=sha(raw)
                if digest in seen:continue
                seen.add(digest)
                # Never use archive or Arrow paths as destination names.
                name=digest+ext;(root/name).write_bytes(raw)
                selected.append(dict(path=name,label=label,group=r["group"],split="test"))
                n+=1
                if n>=per_class*4:break
            if n<per_class:raise ValueError("Insufficient source examples for class "+label)
        inv=root/"inventory.csv"
        with inv.open("w",newline="",encoding="utf-8") as file:
            w=csv.DictWriter(file,fieldnames=["path","label","group","split"]);w.writeheader();w.writerows(selected)
        prepare(SimpleNamespace(root=root,output=output,dataset=source["source"],license=license_text,mode="external",
                                layout="inventory",inventory=inv,task=task,per_class=per_class,seed=seed))
        # Separate acquisition provenance; leave existing manifest/provenance hash unchanged.
        (output/"acquisition.json").write_text(json.dumps(dict(source,seed=seed,selectedRaw=len(selected),
                    sourceCounts=dict(Counter(r["label"] for r in rows)),
                    limitations="Selected bounded sample; source rights and cross-dataset identity/near-duplicate independence require human review."),indent=2)+"\n")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("task",choices=("image","voice"));p.add_argument("--per-class",type=int,default=100)
    p.add_argument("--license-reviewed",action="store_true",required=True)
    p.add_argument("--audio-archive",type=Path,default=BASE/"release_in_the_wild.zip")
    a=p.parse_args()
    if not 50<=a.per_class<=500:raise ValueError("Choose 50–500 per class")
    BASE.mkdir(parents=True,exist_ok=True)
    output=BASE/("independent-"+a.task)
    if output.exists():raise FileExistsError("Already prepared: "+str(output))
    if a.task=="image":
        rows,read,source=image_rows(BASE/"hf-cache")
        stage(rows,read,source,"image_generated",output,a.per_class,IMAGE_LICENSE,42)
    else:
        if not shutil.which("ffmpeg"):raise SystemExit("Install native FFmpeg first: brew install ffmpeg")
        fetch_audio(a.audio_archive)
        digest=hashlib.sha256()
        with a.audio_archive.open("rb") as file:
            for block in iter(lambda:file.read(1024*1024),b""):digest.update(block)
        with zipfile.ZipFile(a.audio_archive) as z:
            rows,read=voice_rows(z)
            stage(rows,read,{"source":"In-the-Wild author ZIP","url":AUDIO_URL,"archiveSha256":digest.hexdigest()},
                  "synthetic_voice",output,a.per_class,AUDIO_LICENSE,42)
    print("Prepared:",output,"; review provenance and independence before evaluating.")
if __name__=="__main__":main()
