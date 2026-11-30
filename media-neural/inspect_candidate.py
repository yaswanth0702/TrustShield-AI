"""Offline, research-only candidate inspection. Never used by the live API."""
import argparse
import json
from pathlib import Path
import torch
from safetensors.torch import load_file
from data import features,sha,MAX_BYTES
from models import build,ARCH

def read_candidate(folder,allow_fixture=False):
    path=folder/"report.json"
    if path.stat().st_size>1024*1024:raise ValueError("Report too large")
    m=json.loads(path.read_text())
    task=m.get("task")
    v2=task=='synthetic_voice' and m.get('architecture')=='lfcc-logmel-residual-v2' and m.get('preprocessVersion')=='media-neural-voice-v2'
    transfer=m.get('preprocessVersion')=='media-transfer-v1' and (task,m.get('architecture')) in (('image_generated','efficientnet-b0-highpass-v3'),('video_manipulation','resnet18-face-lstm-v2'))
    if task not in ARCH or m.get('schema')!=1 or not (transfer or v2 or (m.get('architecture')==ARCH[task] and m.get('preprocessVersion')=='media-neural-v1')):
        raise ValueError("Unknown model format")
    if m.get("fixture") is not False and not allow_fixture:raise ValueError("Fixture model is not a real candidate")
    if m.get("researchOnly") is not True or m.get("activated") is not False:raise ValueError("Unexpected candidate status")
    low,high=m["thresholds"]
    if not 0<low<high<1:raise ValueError("Invalid thresholds")
    weights=folder/"weights.safetensors"
    if not 0<weights.stat().st_size<=80*1024*1024:raise ValueError("Weights too large")
    if sha(weights.read_bytes())!=m["weightsSha256"]:raise ValueError("Weights hash mismatch")
    model=build(task,m['architecture'])
    state=load_file(str(weights),device="cpu")
    if not all(torch.isfinite(v).all().item() for v in state.values()):raise ValueError("Invalid model weights")
    model.load_state_dict(state,strict=True)
    return m,model.eval()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--candidate",type=Path,required=True);p.add_argument("--file",type=Path,required=True)
    a=p.parse_args()
    if not a.file.is_file() or not 0<a.file.stat().st_size<=MAX_BYTES:raise ValueError("File outside size limit")
    m,model=read_candidate(a.candidate)
    with torch.no_grad():
        if m["preprocessVersion"]=="media-transfer-v1":
            from transfer_features import tensor
            score=float(torch.sigmoid(model(torch.from_numpy(tensor(a.file,m["architecture"])).unsqueeze(0))).item())
        elif m["architecture"]=="lfcc-logmel-residual-v2":
            from voice_v2 import features as voice_features
            from data import pcm
            from calibration import apply
            x=voice_features(pcm(a.file))
            score=float(apply(torch.sigmoid(model(torch.from_numpy(x).unsqueeze(0))).item(),m["calibration"]))
        else:
            score=float(torch.sigmoid(model(torch.from_numpy(features(a.file,m["task"])).unsqueeze(0))).item())
    low,high=m["thresholds"]
    state="INCONCLUSIVE" if low<score<high else "MANIPULATION_SIGNALS" if score>=high else "LIMITED_SIGNALS"
    print(json.dumps({"task":m["task"],"score":score,"state":state,"weightsSha256":m["weightsSha256"],
                      "minimumResearchGate":m["minimumResearchGate"],"activated":False,
                      "warning":"Offline research output, uncalibrated and not proof of authenticity. A failed research gate is not eligible for deployment."},indent=2))
if __name__=="__main__":main()
