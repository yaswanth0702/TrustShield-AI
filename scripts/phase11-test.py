#!/usr/bin/env python3
"""Check combined assessments, ownership, evidence persistence and worker integration."""
import argparse
import json
import time
from uuid import uuid4
from smoke import base_url,wait_ready,account,request,require

def check_report(result,kind,missing):
    report=result["riskReport"]
    require(result["score"] is None,"Combined numeric score must be null")
    require(result["method"]==report["policyVersion"]=="risk-aggregation-v1","Policy mismatch")
    require(result["level"]==report["level"],"Level mismatch")
    expected=["TEXT","SMS"] if kind=="SMS_RISK" else ["URL","URL_ML"]
    components=report["components"]
    require([c["detector"] for c in components]==expected,"Wrong component order")
    rule,model=components
    require(rule["status"]=="AVAILABLE" and rule["scoreKind"]=="HEURISTIC","Missing rule result")
    require(rule["method"]=="heuristic-v2" and rule["observedAt"],"Missing rule provenance")
    if missing:
        require(report["status"]=="PARTIAL" and model["status"]=="UNAVAILABLE","Expected explicit partial result")
        require(model["score"] is None and model["errorCode"]=="MODEL_UNAVAILABLE","Missing model error")
    else:
        require(model["status"] in ("AVAILABLE","INCONCLUSIVE"),"Trained model not available")
        require(model["method"].startswith("sms-ml-" if kind=="SMS_RISK" else "url-ml-"),"Wrong trained model")
        require(report["status"]==("AVAILABLE" if model["status"]=="AVAILABLE" else "PARTIAL"),"Wrong completeness")
        if model["status"]=="AVAILABLE":
            require(model["scoreKind"]==("SPAM_MODEL_UNCALIBRATED" if kind=="SMS_RISK" else "PHISHING_MODEL_UNCALIBRATED"),"Wrong model score semantics")
        else:
            require(model["score"] is None and model["scoreKind"]=="NONE","Abstention must not have score")
    require(any("not mean safe" in g for g in report["guidance"]),"Missing safety caveat")
    require(all(c["observedAt"] for c in components),"Missing timestamps")
    flattened=list(dict.fromkeys(e for c in components for e in c["evidence"]))
    require(result["evidence"]==flattened,"Evidence projection inconsistent")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--no-models",action="store_true",help="CI only, without trained artifacts")
    args=parser.parse_args()
    base=base_url();wait_ready(base)
    _,a=account(base);_,b=account(base)
    token=a["accessToken"];other=b["accessToken"]
    try:
        cases=[("SMS_RISK","Congratulations! Claim your free prize now. Act now and pay an upfront fee using a gift card."),
               ("URL_RISK","http://example.invalid/account/verify?code=12345")]
        for kind,content in cases:
            payload={"type":kind,"content":content};key=str(uuid4())
            status,body=request(base,"/api/scans",payload,token,key=key)
            require(status==201,"Combined submission HTTP "+str(status));result=json.loads(body)
            check_report(result,kind,args.no_models)
            id=result["id"]
            status,body=request(base,"/api/scans/"+id,token=token)
            require(status==200 and json.loads(body)==result,"Risk report persistence mismatch")
            status,body=request(base,"/api/scans",payload,token,key=key)
            require(status==201 and json.loads(body)==result,"Replay must preserve original report")
            require(request(base,"/api/scans/"+id,token=other)[0]==404,"Owner isolation failed")
            status,body=request(base,"/api/scans?limit=20",token=token)
            require(status==200 and any(x==result for x in json.loads(body)),"History lost risk report")
            print("PASS:",kind,"policy, detector provenance, independent scores, history and replay",flush=True)
            require(request(base,"/api/scans/"+id,token=token,method="DELETE")[0]==204,"Deletion failed")
            require(request(base,"/api/scans/"+id,token=token)[0]==404,"Deleted report returned")
        require(request(base,"/api/scans",{"type":"URL_RISK","content":"file:///fixture"},token)[0]==400,"Invalid URL accepted")
        status,body=request(base,"/api/jobs",{"type":"URL_RISK","content":cases[1][1]},token)
        require(status==202,"Background combined scan HTTP "+str(status))
        id=json.loads(body)["id"]
        end=time.monotonic()+100
        while time.monotonic()<end:
            status,body=request(base,"/api/jobs/"+id,token=token)
            require(status==200,"Job status unavailable")
            state=json.loads(body)["state"]
            if state=="COMPLETED":break
            if state in ("FAILED","EXPIRED","CANCELLED"):raise RuntimeError("Combined job "+state)
            time.sleep(1)
        else:raise RuntimeError("Combined job timed out")
        status,body=request(base,"/api/scans/"+id,token=token)
        require(status==200,"Missing background report")
        check_report(json.loads(body),"URL_RISK",args.no_models)
        print("PASS: combined background scan, invalid input, owner-scoped deletion",flush=True)
    finally:
        for t in (token,other):request(base,"/api/auth/logout",token=t,method="POST")
if __name__=="__main__":main()
