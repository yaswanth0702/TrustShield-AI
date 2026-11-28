#!/usr/bin/env python3
"""Local API contract and resilience smoke tests."""
import argparse
import json
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request,urlopen
from uuid import UUID,uuid4
from smoke import base_url,wait_ready,require,account,request,ROOT

def call(base,path,payload=None,token=None):
    headers={"Content-Type":"application/json"}
    if token:headers["Authorization"]="Bearer "+token
    if payload is not None:headers["Idempotency-Key"]=str(uuid4())
    req=Request(base+path,data=None if payload is None else json.dumps(payload).encode(),headers=headers)
    try:
        with urlopen(req,timeout=25) as res:return res.status,res.headers,res.read()
    except HTTPError as ex:return ex.code,ex.headers,ex.read()

def problem(result,status,code):
    actual,headers,body=result
    require(actual==status,f"Expected {status}, got {actual}")
    require(headers.get_content_type()=="application/problem+json","Problem media type missing")
    data=json.loads(body)
    require(data["status"]==status and data["code"]==code,"Unexpected error code: "+str(data.get("code")))
    require(str(UUID(headers["X-Correlation-ID"]))==data["correlationId"],"Correlation ID mismatch")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--outage",action="store_true",help="Temporarily stop local inference container")
    args=parser.parse_args()
    base=base_url()
    wait_ready(base)
    _,tokens=account(base)
    token=tokens["accessToken"]
    problem(call(base,"/api/scans"),401,"UNAUTHORIZED")
    problem(call(base,"/api/admin/status",token=token),403,"FORBIDDEN")
    problem(call(base,"/api/scans",{"type":"URL","content":"file:///example"},token),400,"INVALID_SCAN_INPUT")
    problem(call(base,"/api/scans/"+str(uuid4()),token=token),404,"SCAN_NOT_FOUND")
    status,headers,body=call(base,"/api/docs/openapi.yaml")
    require(status==200,"OpenAPI contract unavailable")
    contract=json.loads(body)
    require(contract["openapi"]=="3.0.3" and "/api/scans" in contract["paths"],"Invalid contract")
    print("PASS: problem details, correlation IDs, authorization and OpenAPI",flush=True)
    if args.outage:
        payload={"type":"TEXT","content":"act now"}
        # Verify a healthy request resets any previous failure streak.
        require(call(base,"/api/scans",payload,token)[0]==201,"Detector not healthy before outage")
        subprocess.run(["docker","compose","stop","inference"],cwd=ROOT,check=True)
        try:
            for _ in range(3):
                problem(call(base,"/api/scans",payload,token),503,"DETECTOR_UNAVAILABLE")
            problem(call(base,"/api/scans",payload,token),503,"DETECTOR_CIRCUIT_OPEN")
            require(request(base,"/api/auth/me",token=token)[0]==200,"Unrelated identity service failed")
            print("PASS: detector outage, bounded retries, open circuit and identity isolation",flush=True)
        finally:
            subprocess.run(["docker","compose","up","-d","--wait","--wait-timeout","90","inference"],cwd=ROOT,check=True)
        time.sleep(16)
        status,_,body=call(base,"/api/scans",payload,token)
        require(status==201 and json.loads(body)["score"]==15,"Detector did not recover")
        print("PASS: half-open probe and detector recovery",flush=True)
    request(base,"/api/auth/logout",token=token,method="POST")
if __name__=="__main__":main()
