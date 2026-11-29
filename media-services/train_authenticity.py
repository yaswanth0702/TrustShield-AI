"""Offline research training. Manifest CSV: path,label,group,split; paths relative to dataset root."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from authenticity import VERSION,TASKS,digest,media_vector,score,validate
from inspect_media import inspect,MAX_BYTES

def load_examples(root,manifest,task,feature_loader=None):
    groups={}; hashes={}; rows={k:[] for k in ("train","validation","test")}
    if manifest.stat().st_size>16*1024*1024: raise ValueError("Manifest too large")
    raw=manifest.read_bytes()
    for row in csv.DictReader(raw.decode("utf-8").splitlines()):
        split=row["split"]; group=row["group"].strip(); label=int(row["label"])
        if sum(map(len,rows.values()))>=10000: raise ValueError("Maximum 10000 local training examples")
        if split not in rows or label not in (0,1) or not group: raise ValueError("Invalid manifest row")
        path=(root/row["path"]).resolve()
        if not path.is_relative_to(root) or not path.is_file() or not 0<path.stat().st_size<=MAX_BYTES: raise ValueError("Invalid input path or size")
        if group in groups and groups[group]!=split: raise ValueError("Group leakage")
        groups[group]=split
        sha=digest(path.read_bytes())
        if sha in hashes: raise ValueError("Duplicate file content")
        hashes[sha]=split
        # Parser creates temporary files alongside its input. Copy into a fresh private directory.
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            local=Path(folder)/"input"; local.write_bytes(path.read_bytes())
            if feature_loader is None:
                report=inspect(str(local),include_auth=False)
                x=media_vector(local,task,report)
            else:
                x=feature_loader(local,task)
        if x.shape!=(TASKS[task],) or not np.isfinite(x).all(): raise ValueError("Invalid features")
        rows[split].append((x,label))
        count=sum(map(len,rows.values()))
        if count%50==0: print(f"Extracted {count} feature vectors",flush=True)
    for split,data in rows.items():
        if set(y for _,y in data)!={0,1}: raise ValueError("Both classes required in "+split)
    return rows,digest(raw)

def fit(rows,task):
    x=np.stack([v for v,_ in rows]); y=np.array([v for _,v in rows])
    mean=x.mean(axis=0); scale=np.maximum(x.std(axis=0),1e-6); x=(x-mean)/scale
    weights=np.zeros(x.shape[1]); bias=0.
    balance=np.where(y==1,.5/y.mean(),.5/(1-y.mean()))
    for _ in range(500):
        pred=1/(1+np.exp(-np.clip(x@weights+bias,-50,50)))
        error=(pred-y)*balance
        weights-=.05*(x.T@error/len(y)+.01*weights)
        bias-=.05*error.mean()
    return dict(schema=1,task=task,featureVersion=VERSION,mean=mean.tolist(),scale=scale.tolist(),weights=weights.tolist(),bias=float(bias))

def auc_scored(scored):
    # Mann-Whitney rank statistic, half credit for ties.
    ordered=sorted(scored)
    positive=sum(label for _,label in ordered)
    negative=len(ordered)-positive
    if not positive or not negative:return None
    ranks=0.; i=0
    while i<len(ordered):
        j=i+1
        while j<len(ordered) and ordered[j][0]==ordered[i][0]:j+=1
        ranks+=((i+1+j)/2)*sum(label for _,label in ordered[i:j])
        i=j
    return (ranks-positive*(positive+1)/2)/(positive*negative)

def metrics(model,rows):
    scored=[]
    m=dict(tp=0,tn=0,fp=0,fn=0,abstainedPositive=0,abstainedNegative=0)
    for x,y in rows:
        p=score(model,x)
        if p is not None:scored.append((p,y))
        if p is None or model["low"]<p<model["high"]: key="abstainedPositive" if y else "abstainedNegative"
        elif p>=model["high"]: key="tp" if y else "fp"
        else: key="fn" if y else "tn"
        m[key]+=1
    pos=m["tp"]+m["fn"]+m["abstainedPositive"]; neg=m["tn"]+m["fp"]+m["abstainedNegative"]
    m.update(accuracy=(m["tp"]+m["tn"])/(pos+neg), recall=m["tp"]/pos,specificity=m["tn"]/neg,
             precision=m["tp"]/max(1,m["tp"]+m["fp"]),coverage=1-(m["abstainedPositive"]+m["abstainedNegative"])/(pos+neg))
    m["f1"]=2*m["precision"]*m["recall"]/max(1e-12,m["precision"]+m["recall"])
    m["rocAucScored"]=auc_scored(scored)
    return m

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--task",choices=TASKS,required=True);p.add_argument("--root",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--dataset",required=True);p.add_argument("--license",required=True)
    p.add_argument("--fixture",action="store_true")
    a=p.parse_args()
    rows,sha=load_examples(a.root.resolve(),a.manifest,a.task)
    model=fit(rows["train"],a.task)
    model.update(low=.25,high=.75,fixture=a.fixture,researchOnly=True,manifestSha256=sha,dataset=a.dataset,license=a.license)
    model["validation"]=metrics(model,rows["validation"]);model["test"]=metrics(model,rows["test"])
    raw=json.dumps(model,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x") as out:json.dump({"sha256":digest(raw),"model":model},out,indent=2)
    print(json.dumps({k:model[k] for k in ("task","validation","test","fixture")},indent=2))
    try:validate(model,a.task);print("Candidate passes minimum numerical gate; independent review still required.")
    except ValueError as exc:print("Candidate not eligible for activation:",exc)
if __name__=="__main__":main()
