"""Train one candidate. Never writes to the live authenticity registry."""
import argparse
import json
import random
import sys
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader
from safetensors.torch import save_file
from models import TASKS,ARCH,build
from data import manifest,MediaDataset,sha

GRID=((.25,.75),(.35,.65),(.4,.6),(.45,.55),(.30,.55),(.45,.70),(.20,.50),(.50,.80))
def device_for(requested):
    if requested=="auto":
        return torch.device("cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu")
    if requested=="cuda" and not torch.cuda.is_available():raise ValueError("CUDA unavailable")
    if requested=="mps" and not torch.backends.mps.is_available():raise ValueError("MPS unavailable; use --device cpu")
    return torch.device(requested)

def auc(p,y):
    order=np.argsort(p,kind="stable"); p=p[order];y=y[order]
    n=int(y.sum());m=len(y)-n
    if not n or not m:return None
    ranks=0.;i=0
    while i<len(p):
        j=i+1
        while j<len(p) and p[j]==p[i]:j+=1
        ranks+=(i+1+j)/2*int(y[i:j].sum());i=j
    return float((ranks-n*(n+1)/2)/(n*m))

def metrics(p,y,low,high):
    p=np.asarray(p,dtype=float);y=np.asarray(y,dtype=int)
    if not np.isfinite(p).all() or not np.isin(y,[0,1]).all():raise ValueError("Invalid predictions")
    pos=p>=high;neg=p<=low;abstain=~(pos|neg)
    tp=int((pos&(y==1)).sum());tn=int((neg&(y==0)).sum())
    fp=int((pos&(y==0)).sum());fn=int((neg&(y==1)).sum())
    ap=int((abstain&(y==1)).sum());an=int((abstain&(y==0)).sum())
    recall=tp/max(1,int(y.sum()));specificity=tn/max(1,int((y==0).sum()))
    precision=tp/max(1,tp+fp)
    return dict(tp=tp,tn=tn,fp=fp,fn=fn,abstainedPositive=ap,abstainedNegative=an,
                accuracy=(tp+tn)/len(y),recall=recall,specificity=specificity,precision=precision,
                f1=2*precision*recall/max(1e-12,precision+recall),
                coverage=1-(ap+an)/len(y),rocAuc=auc(p,y))

def threshold(p,y):
    def rank(pair):
        m=metrics(p,y,*pair)
        return (min(m["recall"],m["specificity"]),m["f1"],m["coverage"],pair[1]-pair[0])
    return max(GRID,key=rank)

@torch.no_grad()
def evaluate(model,loader,device):
    model.eval();probs=[];labels=[]
    for x,y in loader:
        z=model(x.to(device))
        if not torch.isfinite(z).all():raise ValueError("Nonfinite model output")
        probs.extend(torch.sigmoid(z).cpu().tolist());labels.extend(y.int().tolist())
    return np.array(probs),np.array(labels)

def loader(rows,task,batch,train=False,seed=42,architecture=None):
    return DataLoader(MediaDataset(rows,task,train,architecture),batch_size=batch,shuffle=train,
                      num_workers=0,generator=torch.Generator().manual_seed(seed))

def gate(m):
    return (min(m["tp"]+m["fn"]+m["abstainedPositive"],m["tn"]+m["fp"]+m["abstainedNegative"])>=50
            and min(m["recall"],m["specificity"])>=.7)

def train(a):
    if a.output.exists():raise FileExistsError("Choose a new candidate directory")
    if not 1<=a.epochs<=100 or not 2<=a.batch<=64 or not 1<=a.patience<=20:raise ValueError("Invalid training limits")
    if not a.dataset.strip() or not a.license.strip():raise ValueError("Dataset provenance required")
    random.seed(a.seed);np.random.seed(a.seed);torch.manual_seed(a.seed)
    torch.set_num_threads(min(4,torch.get_num_threads()))
    device=device_for(a.device)
    transfer=getattr(a,"transfer",False)
    if transfer and a.task not in ("image_generated","video_manipulation"):raise ValueError("Transfer task unsupported")
    if transfer:
        from transfer_manifest import training_manifest
        rows,provenance=training_manifest(a.root,a.manifest,a.task,a.fixture)
    else:rows,provenance=manifest(a.root,a.manifest,a.task,a.fixture)
    print("Training",a.task,"on",device,{k:len(v) for k,v in rows.items()},flush=True)
    architecture='lfcc-logmel-residual-v2' if a.task=='synthetic_voice' and getattr(a,'voice_v2',False) else ARCH[a.task]
    if transfer:architecture={'image_generated':'efficientnet-b0-highpass-v3','video_manipulation':'resnet18-face-lstm-v2'}[a.task]
    improved=architecture=='lfcc-logmel-residual-v2'
    model=build(a.task,architecture,pretrained=transfer and not a.fixture).to(device)
    opt=torch.optim.AdamW(model.parameters(),lr=.0003,weight_decay=.0001)
    labels=[y for _,y in rows["train"]]
    loss_fn=nn.BCEWithLogitsLoss(pos_weight=torch.tensor((len(labels)-sum(labels))/sum(labels),device=device))
    if transfer:opt=torch.optim.AdamW(model.parameters(),lr=.0001,weight_decay=.0001)
    training=loader(rows['train'],a.task,a.batch,True,a.seed,architecture)
    validation=loader(rows['validation'],a.task,a.batch,architecture=architecture)
    best=None;best_auc=-1.;best_epoch=0;history=[]
    for epoch in range(1,a.epochs+1):
        model.train();loss_sum=0.;seen=0
        for batch_index,(x,y) in enumerate(training,1):
            # Avoid a singleton batch in networks with batch normalization.
            if len(y)==1:continue
            x=x.to(device);y=y.to(device)
            opt.zero_grad(set_to_none=True)
            loss=loss_fn(model(x),y)
            if not torch.isfinite(loss):raise ValueError("Nonfinite loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),5.)
            opt.step();loss_sum+=float(loss.detach())*len(y);seen+=len(y)
            if batch_index%25==0:print(f'Epoch {epoch}, batch {batch_index}/{len(training)}, loss {loss_sum/seen:.4f}',flush=True)
        if not seen:raise ValueError("Empty training epoch")
        p,y=evaluate(model,validation,device)
        val_auc=auc(p,y)
        record={"epoch":epoch,"trainLoss":loss_sum/seen,"validationAuc":val_auc}
        history.append(record);print(json.dumps(record),flush=True)
        if val_auc is not None and val_auc>best_auc+1e-6:
            best_auc=val_auc;best_epoch=epoch
            best={k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
        if epoch-best_epoch>=a.patience:break
    if best is None:raise ValueError("No eligible checkpoint")
    model.load_state_dict(best)
    p,y=evaluate(model,validation,device)
    calibration=None
    if improved:
        from calibration import fit,apply,select
        calibration=fit(p,y);p=apply(p,calibration);low,high=select(p,y,metrics)
    else:low,high=threshold(p,y)
    val=metrics(p,y,low,high)
    # Held-out test is evaluated only after checkpoint and thresholds are locked.
    p,y=evaluate(model,loader(rows["test"],a.task,a.batch,architecture=architecture),device)
    if improved:p=apply(p,calibration)
    test=metrics(p,y,low,high)
    a.output.mkdir(parents=True,exist_ok=False)
    weights=a.output/"weights.safetensors";save_file(best,str(weights))
    report={"schema":1,"task":a.task,"architecture":architecture,"preprocessVersion":"media-transfer-v1" if transfer else "media-neural-voice-v2" if improved else "media-neural-v1","calibration":calibration,
            "dataset":a.dataset,"license":a.license,"fixture":a.fixture,"researchOnly":True,
            "device":str(device),"pretrained":transfer and not a.fixture,"torchVersion":str(torch.__version__),"pythonVersion":sys.version,
            "torchvisionVersion":__import__("torchvision").__version__,
            "seed":a.seed,"bestEpoch":best_epoch,"thresholds":[low,high],"splitCounts":{k:len(v) for k,v in rows.items()},
            "validation":val,"test":test,"history":history,"provenance":provenance,
            "weightsSha256":sha(weights.read_bytes()),"minimumResearchGate":not a.fixture and gate(val) and gate(test),
            "activated":False,"limitations":"Scores are not deployment probabilities; calibration if present is fit on the same validation partition as thresholds. Historical benchmark subset, not prospective or cross-domain validation. Fixture runs are never eligible. Native training candidate, not compatible with the live spectral JSON registry."}
    (a.output/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps(report,indent=2,allow_nan=False),flush=True)
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--task",choices=TASKS,required=True)
    for name in ("root","manifest","output"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--dataset",required=True);p.add_argument("--license",required=True)
    p.add_argument("--license-reviewed",action="store_true",required=True)
    p.add_argument("--epochs",type=int,default=15);p.add_argument("--batch",type=int,default=16)
    p.add_argument("--patience",type=int,default=4);p.add_argument("--seed",type=int,default=42)
    p.add_argument("--device",choices=("auto","cpu","mps","cuda"),default="auto")
    p.add_argument("--fixture",action="store_true")
    p.add_argument("--voice-v2",action="store_true")
    p.add_argument("--transfer",action="store_true")
    train(p.parse_args())
if __name__=="__main__":main()
