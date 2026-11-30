"""Explicit local research export. Requires a previously unseen reviewed benchmark."""
import argparse
import csv
import hashlib
import json
import tempfile
from pathlib import Path
import numpy as np
import torch
from PIL import Image
from data import manifest,features,sha,MAX_BYTES
from train import metrics,gate
from inspect_candidate import read_candidate

def independent_rows(root,path,old_rows):
    root=root.resolve()
    if path.stat().st_size>16*1024*1024:raise ValueError("Manifest too large")
    seen={sha(p.read_bytes()) for items in old_rows.values() for p,_ in items}
    rows=[];pixel_seen=set()
    for items in old_rows.values():
        for p,_ in items:
            with Image.open(p) as im:
                pixel_seen.add(sha(im.convert("RGB").tobytes()))
    for r in csv.DictReader(path.read_text().splitlines()):
        if len(rows)>=3000:raise ValueError("Independent benchmark limit 3000")
        if r["split"]!="test" or not r["group"].strip() or r["label"] not in ("0","1"):raise ValueError("Expected reviewed test-only manifest")
        p=(root/r["path"]).resolve()
        if not p.is_relative_to(root) or not p.is_file() or p.suffix.lower() not in {".png",".jpg",".jpeg"} or not 0<p.stat().st_size<=MAX_BYTES:raise ValueError("Invalid sample")
        h=sha(p.read_bytes())
        with Image.open(p) as im:
            if im.size!=(32,32) or im.format not in {"PNG","JPEG"}:raise ValueError("Image benchmark must match 32x32 input domain")
            pix=sha(im.convert("RGB").tobytes())
        if h in seen or pix in pixel_seen:raise ValueError("Independent sample duplicate/overlap")
        seen.add(h);pixel_seen.add(pix);rows.append((p,int(r["label"])))
    if min(sum(y==k for _,y in rows) for k in (0,1))<50:raise ValueError("Need 50 examples per class")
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
    if m["task"]!="image_generated" or not m["minimumResearchGate"] or not all(gate(m[k]) for k in ("validation","test")):
        raise ValueError("Image candidate failed minimum research gate")
    old,provenance=manifest(a.original_root,a.original_manifest,"image_generated")
    for k in ("manifestSha256","sampleBytesSha256"):
        if provenance[k]!=m["provenance"][k]:raise ValueError("Original data provenance mismatch")
    if not a.external_dataset.strip() or not a.external_license.strip():raise ValueError("External provenance required")
    rows=independent_rows(a.external_root,a.external_manifest,old)
    # Fixed input, fixed batch, no executable Python serialization.
    a.registry.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.registry) as tmp:
        temp=Path(tmp);graph=temp/"image.onnx"
        torch.set_num_threads(2)
        torch.onnx.export(model,torch.zeros(1,3,32,32),str(graph),input_names=["image"],output_names=["logit"],
                          opset_version=17,dynamo=False,external_data=False)
        onnx.checker.check_model(str(graph))
        opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
        sess=ort.InferenceSession(str(graph),sess_options=opts,providers=["CPUExecutionProvider"])
        probs=[];reference_probs=[];labels=[];max_error=0.;h=hashlib.sha256()
        for path,y in rows:
            x=features(path,"image_generated")[None]
            with torch.no_grad():ref=float(model(torch.from_numpy(x)).item())
            actual=float(sess.run(["logit"],{"image":x})[0].item())
            if not np.isfinite([ref,actual]).all():raise ValueError("Nonfinite inference")
            max_error=max(max_error,abs(ref-actual))
            probs.append(float(1/(1+np.exp(-np.clip(actual,-40,40)))))
            reference_probs.append(float(1/(1+np.exp(-np.clip(ref,-40,40)))));labels.append(y)
            h.update(bytes.fromhex(sha(path.read_bytes())))
        low,high=m["thresholds"];result=metrics(probs,labels,low,high)
        def classes(values):
            p=np.asarray(values);return np.where(p>=high,1,np.where(p<=low,0,-1))
        if not np.array_equal(classes(probs),classes(reference_probs)):raise ValueError("Export decision parity failed")
        print(json.dumps({"independent":result,"maxLogitError":max_error},indent=2))
        if max_error>1e-3 or not gate(result):raise ValueError("External research or export parity gate failed; no activation")
        meta={"schema":1,"task":"image_generated","researchOnly":True,"fixture":False,
              "architecture":"resnet18-small-stem","preprocessVersion":"media-neural-v1",
              "thresholds":[low,high],"validation":m["validation"],"test":m["test"],"independent":result,
              "externalDataset":a.external_dataset,"externalLicense":a.external_license,
              "externalManifestSha256":sha(a.external_manifest.read_bytes()),"externalBytesSha256":h.hexdigest(),
              "candidateWeightsSha256":m["weightsSha256"],"graphSha256":sha(graph.read_bytes()),"maxLogitError":max_error}
        encoded=json.dumps(meta,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
        version=sha(encoded)
        dest=a.registry/version
        if dest.exists():raise FileExistsError("Version already exists; review existing artifact")
        (temp/"bundle").mkdir()
        graph.rename(temp/"bundle"/"image.onnx")
        (temp/"bundle"/"metadata.json").write_bytes(encoded)
        (temp/"bundle").rename(dest)
        print("Reviewed research export ready:",version)
        print("Not active. Set image-neural.active to this version explicitly after review.")
if __name__=="__main__":main()
