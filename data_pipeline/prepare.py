"""Versioned, offline ETL. Only local data. No model fitting in this phase."""
import argparse
from collections import Counter,defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
import tempfile
from .acquire import CATALOG,digest
from .features import redact_text,text_features,url_features,normalize_text

VERSION="1"
SEED=42
SPLITS=("train","validation","test")
MAX_FILE=128*1024*1024
MAX_ROWS=500_000

def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def input_rows(kind,path):
    if kind=="sms":
        with path.open(encoding="utf-8-sig") as file:
            for line in file:
                parts=line.rstrip("\r\n").split("\t",1)
                yield {"label":parts[0],"text":parts[1] if len(parts)==2 else ""}
    else:
        csv.field_size_limit(512*1024)
        required={"URL","label"} if kind=="url" else {"title","description","company_profile","fraudulent"}
        with path.open(encoding="utf-8-sig",newline="") as file:
            reader=csv.DictReader(file,strict=True)
            if not required.issubset(reader.fieldnames or []) or len(reader.fieldnames)!=len(set(reader.fieldnames)):
                raise ValueError("Unexpected source columns")
            for row in reader:
                yield row

class Components:
    def __init__(self):
        self.parent={}
    def find(self,key):
        self.parent.setdefault(key,key)
        while key!=self.parent[key]:
            self.parent[key]=self.parent[self.parent[key]]
            key=self.parent[key]
        return key
    def union(self,a,b):
        a,b=self.find(a),self.find(b)
        if a!=b:
            low,high=sorted((a,b))
            self.parent[high]=low

def clean(kind,path):
    stats=Counter()
    records={}
    conflicts=set()
    components=Components()
    for row in input_rows(kind,path):
        stats["input"]+=1
        if stats["input"]>MAX_ROWS:raise ValueError("Too many input rows")
        try:
            if None in row:raise ValueError("Unexpected fields")
            if kind=="sms":
                raw=row.get("text") or ""
                if not raw.strip() or len(raw)>20000:raise ValueError("Invalid text")
                text=redact_text(raw)
                key=sha(text);group=key
                record={"text":text,"features":text_features(text)}
                label=CATALOG[kind]["labels"][row["label"]]
            elif kind=="url":
                raw=row["URL"]
                features,host_group=url_features(raw)
                key=sha(raw);group=sha(host_group)
                record={"features":features}
                label=CATALOG[kind]["labels"][row["label"]]
            else:
                desc=row.get("description") or ""
                profile=row.get("company_profile") or ""
                title=row.get("title") or ""
                if not desc.strip() or max(map(len,(desc,profile,title)))>100000:raise ValueError("Invalid job description")
                text=redact_text(" ".join([title,desc]))
                key=sha(text)
                group=sha("desc:"+redact_text(desc))
                # Equal redacted descriptions or nonempty identical profiles stay together transitively.
                components.union(key,group)
                if profile.strip():components.union(key,sha("company:"+normalize_text(profile)))
                record={"text":text,"features":text_features(text)}
                label=CATALOG[kind]["labels"][row["fraudulent"]]
            if not record.get("text","ok"):raise ValueError("Empty normalized text")
        except (ValueError,KeyError,TypeError,AttributeError):
            stats["invalid"]+=1
            continue
        if key in conflicts:
            stats["conflicting_rows"]+=1
            continue
        if key in records:
            if records[key]["label"]!=label:
                conflicts.add(key);del records[key]
                stats["conflicting_keys"]+=1
                stats["conflicting_rows"]+=1
                stats["conflicting_rows"]+=1
            else:stats["duplicates"]+=1
            continue
        records[key]={"id":key,"group":group,"label":label,**record}
    result=list(records.values())
    if kind=="job":
        for record in result:record["group"]=components.find(record["id"])
    stats["accepted"]=len(result)
    # Duplicate counts represent discarded repeated rows; a conflict removes the first retained row as well.
    for field in ("input","invalid","duplicates","conflicting_rows","conflicting_keys","accepted"):
        stats.setdefault(field,0)
    if stats["input"]!=stats["invalid"]+stats["duplicates"]+stats["conflicting_rows"]+stats["accepted"]:
        raise ValueError("Row accounting mismatch")
    return sorted(result,key=lambda r:r["id"]),dict(stats)

def split(records):
    # Stable, group-disjoint assignment. Not exact stratification; report actual per-label counts.
    buckets={name:[] for name in SPLITS}
    for row in records:
        bucket=int(sha(str(SEED)+":"+row["group"])[:16],16)%100
        name="train" if bucket<80 else "validation" if bucket<90 else "test"
        buckets[name].append(row)
    for name,rows in buckets.items():
        if {r["label"] for r in rows}!={0,1}:
            raise ValueError("Both labels must appear in each split: "+name)
    return buckets

def prepare(kind,path,root,*,fixture=False,license_reviewed=None,official=False,allow_count_mismatch=False):
    path=Path(path);root=Path(root)
    if path.stat().st_size>MAX_FILE:raise ValueError("Input file exceeds limit")
    if not fixture and kind=="job" and not license_reviewed:raise ValueError("Review the exact job dataset license and pass --license-reviewed")
    source=CATALOG[kind]
    original_sha=digest(path)
    records,stats=clean(kind,path)
    if digest(path)!=original_sha:raise ValueError("Input changed during ingestion")
    if not fixture and stats["input"]!=source["expected_rows"] and not allow_count_mismatch:
        raise ValueError("Source row count differs from catalog; review the version, then use --allow-count-mismatch if justified")
    buckets=split(records)
    prefix="fixture" if fixture else "source"
    destination=root/kind/(prefix+"-"+original_sha+"-v"+VERSION)
    destination.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if destination.exists():
        manifest=json.loads((destination/"manifest.json").read_text())
        if manifest["input_sha256"]!=original_sha or manifest["pipeline_version"]!=VERSION or manifest["fixture"]!=fixture:
            raise ValueError("Existing version mismatch")
        if not all(digest(destination/(name+".jsonl"))==manifest["files"][name+".jsonl"] for name in SPLITS):
            raise ValueError("Prepared artifact checksum mismatch")
        return destination,manifest
    with tempfile.TemporaryDirectory(prefix=".prepare-",dir=destination.parent) as tmp:
        stage=Path(tmp)/"stage";stage.mkdir(mode=0o700)
        hashes={};counts={}
        for name,rows in buckets.items():
            output=stage/(name+".jsonl")
            with output.open("x",encoding="utf-8") as file:
                for row in rows:file.write(json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n")
            hashes[output.name]=digest(output)
            counts[name]={str(k):v for k,v in sorted(Counter(r["label"] for r in rows).items())}
        manifest={"dataset":kind,"title":source["title"],"source":source["url"],"citation":source["citation"],
                  "license":license_reviewed if kind=="job" and license_reviewed else source["license"],"input_sha256":original_sha,"pipeline_version":VERSION,
                  "fixture":fixture,"provenance":"synthetic_test_fixture" if fixture else "catalogued_download" if official else "operator_supplied_unverified_copy",
                  "expected_rows":source["expected_rows"],"row_count_matches_catalog":stats["input"]==source["expected_rows"],
                  "task":source["task"],"label_mapping":source["labels"],"seed":SEED,"statistics":stats,
                  "split_labels":counts,"files":hashes,
                  "limitations":"Exact normalized deduplication; approximate group-disjoint splits, no temporal or near-duplicate guarantee. Text redaction is best effort, not anonymization."}
        (stage/"manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
        stage.rename(destination)
    return destination,manifest

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("kind",choices=CATALOG)
    p.add_argument("--input",type=Path)
    p.add_argument("--root",type=Path,default=Path("data/processed"))
    p.add_argument("--license-reviewed",help="License/terms of manually supplied job dataset; review before use")
    p.add_argument("--allow-count-mismatch",action="store_true",help="Only after reviewing source version differences")
    args=p.parse_args()
    official=args.input is None and args.kind!="job"
    if args.input is None:
        path=Path("data/raw")/args.kind/CATALOG[args.kind]["member"]
        if official:
            meta=json.loads((path.parent/"acquisition.json").read_text())
            if meta["file_sha256"]!=digest(path) or meta["source_url"]!=CATALOG[args.kind]["download"]:
                raise ValueError("Source acquisition manifest mismatch")
    else:path=args.input
    destination,manifest=prepare(args.kind,path,args.root,license_reviewed=args.license_reviewed,official=official,allow_count_mismatch=args.allow_count_mismatch)
    print(json.dumps({"destination":str(destination),"statistics":manifest["statistics"],"split_labels":manifest["split_labels"],"sha256":manifest["input_sha256"]},indent=2))
if __name__=="__main__":main()
