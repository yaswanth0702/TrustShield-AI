#!/usr/bin/env python3
"""Local authenticated database regression. Adds harmless test records."""
import concurrent.futures
import json
import subprocess
from uuid import uuid4
from smoke import base_url, wait_ready, require, ROOT, account, request

def submit(base, key, text, token):
    status,body=request(base,"/api/scans",{"type":"TEXT","content":text},token,key=key)
    return status,json.loads(body) if status==201 else None

def main():
    base=base_url()
    wait_ready(base)
    _,tokens=account(base)
    token=tokens["accessToken"]
    key=str(uuid4())
    text="Act now and pay an upfront fee using a gift card."
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(lambda _:submit(base,key,text,token),range(8)))
    require(all(status==201 for status,_ in results),"Concurrent submissions failed")
    ids={result["id"] for _,result in results}
    require(len(ids)==1,"Duplicate scans created")
    require(all(result["score"]==70 and len(result["evidence"])==3 for _,result in results),"Evidence mismatch")
    status,result=submit(base,key,text,token)
    require(status==201 and result["id"] in ids,"Replay did not return original")
    require(submit(base,key,"different harmless content",token)[0]==409,"Conflicting replay accepted")
    require(submit(base,"short",text,token)[0]==400,"Malformed key accepted")
    print("PASS: eight concurrent requests, single scan ID, replay, conflict and invalid key",flush=True)
    with (ROOT/"scripts/test-database.sql").open("rb") as sql:
        subprocess.run(["docker","compose","exec","-T","db","psql","-X","-v","ON_ERROR_STOP=1",
                        "-U","trustshield","-d","trustshield"],cwd=ROOT,stdin=sql,check=True)
    request(base,"/api/auth/logout",token=token,method="POST")

if __name__=="__main__":
    main()
