#!/usr/bin/env python3
"""Run on the local Compose preview only. Adds harmless test scans."""
import concurrent.futures
import json
import subprocess
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4
from smoke import base_url, wait_ready, require, ROOT

def submit(base, key, text):
    req = Request(base + "/api/scans",
        data=json.dumps({"type":"TEXT","content":text}).encode(),
        headers={"Content-Type":"application/json","Idempotency-Key":key})
    try:
        with urlopen(req,timeout=20) as res:
            return res.status, json.loads(res.read())
    except HTTPError as exc:
        return exc.code, None

def main():
    base = base_url()
    wait_ready(base)
    key = str(uuid4())
    text = "Act now and pay an upfront fee using a gift card."
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _:submit(base,key,text), range(8)))
    require(all(status == 201 for status,_ in results), "Concurrent submissions failed")
    ids = {result["id"] for _,result in results}
    require(len(ids)==1, "Duplicate scans created")
    require(all(result["score"] == 70 and len(result["evidence"]) == 3 for _,result in results),
            "Concurrent evidence mismatch")
    status, result = submit(base,key,text)
    require(status == 201 and result["id"] in ids,"Replay did not return original")
    status,_ = submit(base,key,"different harmless content")
    require(status == 409,"Conflicting replay was not rejected")
    status,_ = submit(base,"short",text)
    require(status == 400,"Malformed key was not rejected")
    print("PASS: eight concurrent requests, single scan ID, replay, conflict and invalid key",flush=True)
    with (ROOT/"scripts/test-database.sql").open("rb") as sql:
        subprocess.run(["docker","compose","exec","-T","db","psql","-X","-v","ON_ERROR_STOP=1",
                        "-U","trustshield","-d","trustshield"],cwd=ROOT,stdin=sql,check=True)

if __name__=="__main__":
    main()
