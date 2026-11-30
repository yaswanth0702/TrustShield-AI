"""Explicit multi-domain positive-class split checks for transfer experiments."""
import csv,hashlib
from pathlib import Path
from data import manifest

def domains(path):
    if path.stat().st_size>16*1024*1024:raise ValueError("Manifest size")
    with path.open(newline="",encoding="utf-8") as handle:
        reader=csv.DictReader(handle)
        if not {"path","label","group","split","domain"}.issubset(reader.fieldnames or []):
            raise ValueError("Transfer manifest requires path,label,group,split,domain")
        groups=set();positive={};seen=set()
        for row in reader:
            group=row["group"].strip();domain=row["domain"].strip().casefold();split=row["split"]
            if not group or not domain or row["label"] not in ("0","1"):raise ValueError("Missing reviewed domain/group/label")
            if row["path"] in seen:raise ValueError("Duplicate path")
            seen.add(row["path"]);groups.add(group)
            if row["label"]=="1":positive.setdefault(split,set()).add(domain)
    return groups,positive

def training_manifest(root,path,task,fixture=False):
    rows,provenance=manifest(root,path,task,fixture)
    _,d=domains(path)
    if set(d)!={"train","validation","test"} or len(d["train"])<2 or any(d[a]&d[b] for a,b in (("train","validation"),("train","test"),("validation","test"))):
        raise ValueError("Require two or more positive training domains and unseen positive validation/test domains")
    provenance["positiveDomains"]={k:sorted(v) for k,v in d.items()}
    return rows,provenance

def external_domains(original,external):
    old,od=domains(original);new,nd=domains(external)
    if old&new or set(nd)!={"test"} or set.union(*od.values())&nd["test"]:
        raise ValueError("External source group or positive generator/manipulation domain overlap")
    return sorted(nd["test"])
