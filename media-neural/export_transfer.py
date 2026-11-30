"""Independent transfer benchmark, fixed-shape ONNX parity and registration."""
import argparse,csv,hashlib,json,tempfile,subprocess
from pathlib import Path
import numpy as np
import torch
from data import sha,MAX_BYTES
from transfer_manifest import training_manifest,external_domains
from transfer_features import IMAGE_ARCH,VIDEO_ARCH,SHAPES,tensor
from inspect_candidate import read_candidate
from train import metrics,gate
from neural_visual import validate
from PIL import Image,ImageOps

def fingerprint(path,arch):
    if arch==IMAGE_ARCH:
        with Image.open(path) as im:
            return sha(ImageOps.exif_transpose(im).convert("RGB").resize((224,224),Image.Resampling.BILINEAR).tobytes())
    return sha(path.read_bytes())

def main():
    p=argparse.ArgumentParser()
    for k in ("candidate","original-root","original-manifest","external-root","external-manifest","registry"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--external-dataset",required=True);p.add_argument("--external-license",required=True)
    p.add_argument("--reviewed-independent-research",action="store_true",required=True)
    a=p.parse_args()
    import onnx,onnxruntime as ort
    m,model=read_candidate(a.candidate);arch=m["architecture"];task=m["task"]
    if arch not in SHAPES or not m["minimumResearchGate"] or not all(gate(m[k]) for k in ("validation","test")):raise ValueError("Candidate not eligible")
    if not a.external_dataset.strip() or not a.external_license.strip():raise ValueError("External provenance required")
    old,provenance=training_manifest(a.original_root,a.original_manifest,task)
    for k in ("manifestSha256","sampleBytesSha256","positiveDomains"):
        if provenance[k]!=m["provenance"][k]:raise ValueError("Original data changed")
    if a.external_manifest.stat().st_size>16*1024*1024:raise ValueError("Manifest limit")
    domains=external_domains(a.original_manifest,a.external_manifest)
    if a.external_dataset.lower().find("biggan")>=0 or any("biggan" in d.lower() for d in domains):raise ValueError("Previously examined BigGAN benchmark is not a fresh final test")
    seen={fingerprint(p,arch) for items in old.values() for p,_ in items};rows=[];root=a.external_root.resolve()
    with a.external_manifest.open(newline="",encoding="utf-8") as handle:
        for r in csv.DictReader(handle):
            if len(rows)>=3000 or r["split"]!="test" or r["label"] not in ("0","1"):raise ValueError("External manifest invalid")
            path=(root/r["path"]).resolve()
            if not path.is_relative_to(root) or not path.is_file() or not 0<path.stat().st_size<=MAX_BYTES:raise ValueError("External path or size")
            if path.suffix.lower() not in ({".png",".jpg",".jpeg"} if arch==IMAGE_ARCH else {".mp4"}):raise ValueError("Unsupported type")
            h=fingerprint(path,arch)
            if h in seen:raise ValueError("Duplicate or overlap")
            seen.add(h);rows.append((path,int(r["label"])))
    if min(sum(y==k for _,y in rows) for k in (0,1))<50:raise ValueError("Need at least 50 per class")
    expected="neural-image" if arch==IMAGE_ARCH else "neural-video"
    if a.registry.name!=expected:raise ValueError("Wrong registry directory")
    a.registry.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.registry) as tmp:
        temp=Path(tmp);name="image" if arch==IMAGE_ARCH else "visual";graph=temp/(name+".onnx")
        torch.set_num_threads(2)
        torch.onnx.export(model,torch.zeros(SHAPES[arch]),str(graph),input_names=[name],output_names=["logit"],opset_version=17,dynamo=False,external_data=False)
        onnx.checker.check_model(str(graph))
        if graph.stat().st_size>80*1024*1024:raise ValueError("Graph too large")
        opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
        session=ort.InferenceSession(str(graph),sess_options=opts,providers=["CPUExecutionProvider"])
        scores=[];refs=[];labels=[];error=0.;h=hashlib.sha256();unsupported=0
        low,high=m["thresholds"]
        for path,y in rows:
            labels.append(y);h.update(bytes.fromhex(sha(path.read_bytes())))
            try:x=tensor(path,arch)[None]
            except (ValueError,OSError,subprocess.SubprocessError):
                scores.append((low+high)/2);refs.append((low+high)/2);unsupported+=1;continue
            with torch.no_grad():ref=float(model(torch.from_numpy(x)).item())
            actual=float(session.run(["logit"],{name:x})[0].item())
            if not np.isfinite([ref,actual]).all():raise ValueError("Nonfinite inference")
            error=max(error,abs(ref-actual))
            scores.append(float(1/(1+np.exp(-np.clip(actual,-40,40)))))
            refs.append(float(1/(1+np.exp(-np.clip(ref,-40,40)))))
        def classes(p):
            p=np.array(p);return np.where(p>=high,1,np.where(p<=low,0,-1))
        result=metrics(scores,labels,low,high)
        # Unsupported inputs count as abstentions; AUC uses midpoint scores for those inputs.
        result["unsupportedInputs"]=unsupported
        print(json.dumps({"independent":result,"unsupported":unsupported,"maxLogitError":error,"positiveDomains":domains},indent=2))
        if error>1e-3 or not np.array_equal(classes(scores),classes(refs)) or not gate(result):raise ValueError("Independent or parity gate failed; no registration")
        meta={"schema":1,"task":task,"architecture":arch,"preprocessVersion":m["preprocessVersion"],"fixture":False,"researchOnly":True,
              "validation":m["validation"],"test":m["test"],"independent":result,"thresholds":m["thresholds"],
              "externalDataset":a.external_dataset,"externalLicense":a.external_license,"externalDomains":domains,
              "externalManifestSha256":sha(a.external_manifest.read_bytes()),"externalBytesSha256":h.hexdigest(),
              "graphSha256":sha(graph.read_bytes()),"candidateWeightsSha256":m["weightsSha256"],"maxLogitError":error}
        if task=="video_manipulation":validate(meta,task)
        raw=json.dumps(meta,sort_keys=True,separators=(",",":"),allow_nan=False).encode();version=sha(raw)
        dest=a.registry/version
        if dest.exists():raise FileExistsError("Bundle already exists")
        bundle=temp/"bundle";bundle.mkdir();graph.rename(bundle/graph.name);(bundle/"metadata.json").write_bytes(raw);bundle.rename(dest)
        print("Registered research bundle",version,"; inactive")
if __name__=="__main__":main()
