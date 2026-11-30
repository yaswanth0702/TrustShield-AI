"""Independent face/video evaluation and fixed-shape ONNX export, no activation."""
import argparse,csv,hashlib,json,sys,tempfile
from pathlib import Path
import numpy as np
import torch
from data import manifest,features,sha,MAX_BYTES
from train import metrics,gate
from inspect_candidate import read_candidate
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"media-services"))
from neural_visual import SPEC,validate,input_tensor

def independent(root,path,old,old_manifest,task):
    root=root.resolve()
    if path.stat().st_size>16*1024*1024:raise ValueError("Manifest too large")
    groups={r["group"].strip() for r in csv.DictReader(old_manifest.read_text().splitlines())}
    seen={sha(p.read_bytes()) for items in old.values() for p,_ in items}
    rows=[]
    for r in csv.DictReader(path.read_text().splitlines()):
        if len(rows)>=3000:raise ValueError("External limit")
        if r["split"]!="test" or not r["group"].strip() or r["group"].strip() in groups or r["label"] not in ("0","1"):
            raise ValueError("Invalid external split, label or overlapping group")
        p=(root/r["path"]).resolve()
        exts={".png",".jpg",".jpeg"} if task=="face_manipulation" else {".mp4"}
        if not p.is_relative_to(root) or not p.is_file() or p.suffix.lower() not in exts or not 0<p.stat().st_size<=MAX_BYTES:
            raise ValueError("Invalid sample")
        h=sha(p.read_bytes())
        if h in seen:raise ValueError("Duplicate file bytes")
        seen.add(h);rows.append((p,int(r["label"])))
    if min(sum(y==k for _,y in rows) for k in (0,1))<50:raise ValueError("Need 50 per class")
    return rows

def main():
    p=argparse.ArgumentParser()
    for k in ("candidate","original-root","original-manifest","external-root","external-manifest","registry"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--external-dataset",required=True);p.add_argument("--external-license",required=True)
    p.add_argument("--reviewed-independent-research",action="store_true",required=True)
    a=p.parse_args()
    import onnx
    import onnxruntime as ort
    m,model=read_candidate(a.candidate);task=m["task"]
    if task not in SPEC or not m["minimumResearchGate"] or not all(gate(m[k]) for k in ("validation","test")):
        raise ValueError("Candidate failed historical gate")
    if not a.external_dataset.strip() or not a.external_license.strip():raise ValueError("External provenance required")
    old,provenance=manifest(a.original_root,a.original_manifest,task)
    for k in ("manifestSha256","sampleBytesSha256"):
        if provenance[k]!=m["provenance"][k]:raise ValueError("Original provenance mismatch")
    rows=independent(a.external_root,a.external_manifest,old,a.original_manifest,task)
    a.registry.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.registry) as tmp:
        temp=Path(tmp);graph=temp/"visual.onnx";torch.set_num_threads(2)
        torch.onnx.export(model,torch.zeros(SPEC[task][2]),str(graph),input_names=["visual"],output_names=["logit"],
                          opset_version=17,dynamo=False,external_data=False)
        onnx.checker.check_model(str(graph))
        opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
        session=ort.InferenceSession(str(graph),sess_options=opts,providers=["CPUExecutionProvider"])
        scores=[];refs=[];labels=[];max_error=0.;h=hashlib.sha256()
        for path,y in rows:
            x=input_tensor(path,task)
            np.testing.assert_allclose(x,features(path,task)[None],rtol=1e-5,atol=1e-5)
            with torch.no_grad():ref=float(model(torch.from_numpy(x)).item())
            actual=float(session.run(["logit"],{"visual":x})[0].item())
            if not np.isfinite([ref,actual]).all():raise ValueError("Nonfinite inference")
            max_error=max(max_error,abs(ref-actual))
            scores.append(float(1/(1+np.exp(-np.clip(actual,-40,40)))))
            refs.append(float(1/(1+np.exp(-np.clip(ref,-40,40)))))
            labels.append(y);h.update(bytes.fromhex(sha(path.read_bytes())))
        low,high=m["thresholds"]
        def classes(p):
            p=np.asarray(p);return np.where(p>=high,1,np.where(p<=low,0,-1))
        if not np.array_equal(classes(scores),classes(refs)):raise ValueError("Decision parity failed")
        result=metrics(scores,labels,low,high)
        print(json.dumps({"independent":result,"maxLogitError":max_error},indent=2))
        if max_error>1e-3 or not gate(result):raise ValueError("Independent gate failed; no activation")
        meta={"schema":1,"task":task,"architecture":m["architecture"],"preprocessVersion":m["preprocessVersion"],
              "fixture":False,"researchOnly":True,"thresholds":m["thresholds"],"validation":m["validation"],"test":m["test"],
              "independent":result,"externalDataset":a.external_dataset,"externalLicense":a.external_license,
              "externalManifestSha256":sha(a.external_manifest.read_bytes()),"externalBytesSha256":h.hexdigest(),
              "candidateWeightsSha256":m["weightsSha256"],"graphSha256":sha(graph.read_bytes()),"maxLogitError":max_error}
        validate(meta,task)
        raw=json.dumps(meta,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
        version=sha(raw);dest=a.registry/version
        if dest.exists():raise FileExistsError("Version exists")
        bundle=temp/"bundle";bundle.mkdir();graph.rename(bundle/"visual.onnx")
        (bundle/"metadata.json").write_bytes(raw);bundle.rename(dest)
        print("Reviewed research bundle:",version,"(not active)")
if __name__=="__main__":main()
