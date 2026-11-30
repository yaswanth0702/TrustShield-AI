"""Check explicitly activated research models through authenticated API. Uses reviewed local files."""
import argparse
import json
from pathlib import Path
from smoke import base_url,wait_ready,account,request,require
# Existing integration script filename has a hyphen.
from importlib import import_module
upload=import_module("phase14-test").upload

def main():
    p=argparse.ArgumentParser();p.add_argument("--image",type=Path);p.add_argument("--voice",type=Path);p.add_argument("--face",type=Path);p.add_argument("--video",type=Path)
    a=p.parse_args()
    if not any((a.image,a.voice,a.face,a.video)):p.error("Supply an evaluated local research image and/or normalized WAV")
    base=base_url();wait_ready(base);_,tokens=account(base);token=tokens["accessToken"]
    try:
        for path,task in ((a.image,"image_generated"),(a.voice,"synthetic_voice"),(a.face,"face_manipulation"),(a.video,"video_manipulation")):
            if path is None:continue
            if not 0<path.stat().st_size<=8*1024*1024:raise ValueError("File size")
            status,body=upload(base,path.read_bytes(),token)
            require(status==200,"Inspection failed: "+str(status))
            report=json.loads(body)
            require(report["authenticity"]=="NOT_ASSESSED","Unexpected authenticity verdict")
            result=next(x for x in report["authenticityAssessments"] if x["task"]==task)
            require(result["status"] in ("MANIPULATION_SIGNALS","LIMITED_SIGNALS","INCONCLUSIVE") and result["score"] is not None,
                    "Neural inference unavailable or input outside supported domain")
            directory={"image_generated":"image","synthetic_voice":"voice","face_manipulation":"face","video_manipulation":"video"}[task]
            pointer=Path(__file__).resolve().parents[1]/"models/media-auth"/("neural-"+directory)/(directory+"-neural.active")
            require(result["modelVersion"]==pointer.read_text().strip(),"Wrong model version")
            print("PASS:",task,result["modelVersion"],result["status"],flush=True)
    finally:request(base,"/api/auth/logout",token=token,method="POST")
if __name__=="__main__":main()
