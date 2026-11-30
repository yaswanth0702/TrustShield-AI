"""Check reviewed inventory before GPU training. No label inference or exclusions."""
import argparse,collections,json,subprocess
from pathlib import Path
from transfer_manifest import training_manifest
from transfer_features import IMAGE_ARCH,VIDEO_ARCH,tensor

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--task",choices=("image_generated","video_manipulation"),required=True)
    p.add_argument("--root",type=Path,required=True);p.add_argument("--manifest",type=Path,required=True)
    a=p.parse_args()
    rows,provenance=training_manifest(a.root,a.manifest,a.task)
    arch=IMAGE_ARCH if a.task=="image_generated" else VIDEO_ARCH
    bad=[];counts=collections.Counter()
    for split,items in rows.items():
        for path,label in items:
            try:
                tensor(path,arch)
                counts[f"{split}/{label}/valid"]+=1
            except (ValueError,OSError,subprocess.SubprocessError):
                counts[f"{split}/{label}/unsupported"]+=1
                if len(bad)<20:bad.append(str(path.relative_to(a.root.resolve())))
    print(json.dumps({"counts":dict(counts),"unsupportedExamples":bad,"provenance":provenance},indent=2))
    if bad:raise SystemExit("Review unsupported media and record selection limitations before training. No silent exclusions.")
if __name__=="__main__":main()
