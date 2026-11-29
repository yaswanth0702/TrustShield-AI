#!/usr/bin/env python3
"""Local API integration with actual activated model artifacts."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ml_pipeline.runtime import load,model_id
from smoke import base_url,wait_ready,account,request,require,ROOT

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--no-models",action="store_true",help="CI only, with no activated artifacts")
    a=p.parse_args()
    base=base_url()
    wait_ready(base)
    _,tokens=account(base)
    token=tokens["accessToken"]
    try:
        for task,kind,content in [("sms","SMS","Congratulations! Claim your free prize now"),
                                  ("url","URL_ML","https://example.invalid/login?ref=123")]:
            status,body=request(base,"/api/scans",{"type":kind,"content":content},token)
            if a.no_models:
                require(status==503,kind+" should fail explicitly without model")
                continue
            model=load(ROOT/"models"/(task+"-trained.json"),task)
            require(status==201,kind+" failed: "+str(status))
            result=json.loads(body)
            require(result["method"]==task+"-ml-"+model_id(model),"Wrong active version")
            require(result["score"] is None if result["level"]=="INCONCLUSIVE" else 0<=result["score"]<=100,
                    "Invalid result")
            require(bool(result["evidence"]),"No explanation")
            status,stored=request(base,"/api/scans/"+result["id"],token=token)
            require(status==200 and json.loads(stored)==result,"Model result persistence failed")
            print("PASS:",kind,"version, response and persisted assessment")
        status,body=request(base,"/api/scans",{"type":"URL","content":"https://example.invalid"},token)
        require(status==201 and json.loads(body)["method"]=="heuristic-v2","Rule URL regression")
        print("PASS: rule scanner remains separate"+("; missing models correctly unavailable" if a.no_models else ""))
    finally:
        request(base,"/api/auth/logout",token=token,method="POST")
if __name__=="__main__":main()
