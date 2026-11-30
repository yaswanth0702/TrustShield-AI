"""Export reviewed voice candidate after genuinely independent evaluation."""
import argparse
import csv
import hashlib
import json
import sys
import tempfile
from pathlib import Path
import numpy as np
import torch
from data import manifest,sha,MAX_BYTES
from train import metrics,gate
from inspect_candidate import read_candidate
from voice_v2 import features as training_features
# Use the same pure NumPy preprocessing shipped in the media container.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"media-services"))
from neural_voice import pcm,validate
from voice_features import features,apply

def independent(root,path,old,original_manifest):
    root=root.resolve()
    if path.stat().st_size>16*1024*1024:raise ValueError("Manifest too large")
    old_groups={r["group"].strip() for r in csv.DictReader(original_manifest.read_text().splitlines())}
    seen={sha(pcm(p)) for items in old.values() for p,_ in items}
    rows=[]
    for r in csv.DictReader(path.read_text().splitlines()):
        if len(rows)>=3000:raise ValueError("Independent benchmark limit")
        group=r["group"].strip()
        if r["split"]!="test" or not group or group in old_groups or r["label"] not in ("0","1"):
            raise ValueError("Expected reviewed independent test-only speaker groups")
        p=(root/r["path"]).resolve()
        if not p.is_relative_to(root) or not p.is_file() or p.suffix.lower()!=".wav" or not 0<p.stat().st_size<=MAX_BYTES:
            raise ValueError("Invalid sample")
        raw=pcm(p);h=sha(raw)
        if h in seen:raise ValueError("Duplicate normalized PCM")
        seen.add(h)
        features(raw) # Reject unsupported clips rather than silently exclude.
        rows.append((p,int(r["label"])))
    if min(sum(y==k for _,y in rows) for k in (0,1))<50:raise ValueError("Need 50 clips per class")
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
    m,model=read_candidate(a.candidate)
    if m["task"]!="synthetic_voice" or m["architecture"]!="lfcc-logmel-residual-v2" or not m["minimumResearchGate"] or not all(gate(m[k]) for k in ("validation","test")):
        raise ValueError("Voice candidate failed research gate or unsupported architecture")
    old,provenance=manifest(a.original_root,a.original_manifest,"synthetic_voice")
    for k in ("manifestSha256","sampleBytesSha256"):
        if provenance[k]!=m["provenance"][k]:raise ValueError("Original provenance mismatch")
    if not a.external_dataset.strip() or not a.external_license.strip():raise ValueError("External provenance required")
    rows=independent(a.external_root,a.external_manifest,old,a.original_manifest)
    a.registry.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.registry) as tmp:
        temp=Path(tmp);graph=temp/"voice.onnx"
        torch.set_num_threads(2)
        torch.onnx.export(model,torch.zeros(1,2,64,512),str(graph),input_names=["audio"],output_names=["logit"],
                          opset_version=17,dynamo=False,external_data=False)
        onnx.checker.check_model(str(graph))
        opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
        session=ort.InferenceSession(str(graph),sess_options=opts,providers=["CPUExecutionProvider"])
        probs=[];reference_probs=[];labels=[];max_error=0.;h=hashlib.sha256()
        for path,y in rows:
            raw=pcm(path);x=features(raw)[None]
            np.testing.assert_allclose(x,training_features(raw)[None],rtol=1e-5,atol=1e-5)
            with torch.no_grad():ref=float(model(torch.from_numpy(x)).item())
            actual=float(session.run(["logit"],{"audio":x})[0].item())
            if not np.isfinite([ref,actual]).all():raise ValueError("Nonfinite logit")
            max_error=max(max_error,abs(ref-actual))
            probs.append(float(apply(1/(1+np.exp(-np.clip(actual,-40,40))),m["calibration"])))
            reference_probs.append(float(apply(1/(1+np.exp(-np.clip(ref,-40,40))),m["calibration"])))
            labels.append(y);h.update(bytes.fromhex(sha(raw)))
        low,high=m["thresholds"];result=metrics(probs,labels,low,high)
        def classes(values):
            p=np.asarray(values);return np.where(p>=high,1,np.where(p<=low,0,-1))
        if not np.array_equal(classes(probs),classes(reference_probs)):raise ValueError("Export decision parity failed")
        print(json.dumps({"independent":result,"maxLogitError":max_error},indent=2))
        if max_error>1e-3 or not gate(result):raise ValueError("External research or parity gate failed; no activation")
        meta={"schema":1,"task":"synthetic_voice","architecture":m["architecture"],"preprocessVersion":m["preprocessVersion"],
              "researchOnly":True,"fixture":False,"thresholds":m["thresholds"],"calibration":m["calibration"],
              "validation":m["validation"],"test":m["test"],"independent":result,
              "externalDataset":a.external_dataset,"externalLicense":a.external_license,
              "externalManifestSha256":sha(a.external_manifest.read_bytes()),"externalBytesSha256":h.hexdigest(),
              "candidateWeightsSha256":m["weightsSha256"],"graphSha256":sha(graph.read_bytes()),"maxLogitError":max_error}
        validate(meta)
        encoded=json.dumps(meta,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
        version=sha(encoded);dest=a.registry/version
        if dest.exists():raise FileExistsError("Version exists")
        bundle=temp/"bundle";bundle.mkdir();graph.rename(bundle/"voice.onnx")
        (bundle/"metadata.json").write_bytes(encoded);bundle.rename(dest)
        print("Reviewed voice research bundle ready:",version,"(not active)")
if __name__=="__main__":main()
