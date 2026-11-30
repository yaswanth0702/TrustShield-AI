#!/usr/bin/env python3
"""Local background-job integration and optional outage tests. Adds disposable fixtures."""
import argparse
import concurrent.futures
import json
import subprocess
import time
from uuid import UUID,uuid4
from smoke import ROOT,base_url,wait_ready,account,request,require

def compose(*args):
    subprocess.run(["docker","compose",*args],cwd=ROOT,check=True)
def query(sql):
    return subprocess.check_output(["docker","compose","exec","-T","db","psql","-X","-At","-v","ON_ERROR_STOP=1",
        "-U","trustshield","-d","trustshield","-c",sql],cwd=ROOT,text=True).strip()
def submit(base,token,key,payload,priority=5):
    status,body=request(base,"/api/jobs?priority="+str(priority),payload,token,key=key)
    return status,json.loads(body)
def poll(base,token,id,timeout=100):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        status,body=request(base,"/api/jobs/"+id,token=token)
        require(status==200,"Job status failed")
        job=json.loads(body)
        if job["state"] in ("COMPLETED","FAILED","EXPIRED","CANCELLED"):return job
        time.sleep(1)
    raise RuntimeError("Job timed out: "+id)
def main():
    p=argparse.ArgumentParser();p.add_argument("--outage",action="store_true");args=p.parse_args()
    base=base_url();wait_ready(base)
    _,a=account(base);_,b=account(base)
    token=a["accessToken"];other=b["accessToken"]
    status,profile=request(base,"/api/auth/me",token=token)
    require(status==200,"Profile unavailable")
    owner=str(UUID(json.loads(profile)["id"]))
    payload={"type":"TEXT","content":"Act now and pay an upfront fee using a gift card."}
    key=str(uuid4())
    try:
        require(request(base,"/api/jobs")[0]==401,"Anonymous access")
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            responses=list(pool.map(lambda _:submit(base,token,key,payload),range(4)))
        require(all(s==202 for s,_ in responses),"Concurrent submission failed; HTTP statuses: "+str([s for s,_ in responses]))
        ids={j["id"] for _,j in responses}
        require(len(ids)==1,"Duplicate job")
        id=str(UUID(ids.pop()))
        require(submit(base,token,key,{"type":"TEXT","content":"different"})[0]==409,"Conflicting input accepted")
        require(submit(base,token,key,payload,2)[0]==409,"Conflicting priority accepted")
        require(request(base,"/api/jobs/"+id,token=other)[0]==404,"Owner isolation failed")
        job=poll(base,token,id)
        require(job["state"]=="COMPLETED","Expected completed job: "+str(job))
        status,body=request(base,"/api/scans/"+id,token=token)
        require(status==200 and json.loads(body)["score"]==70,"Assessment missing")
        require(request(base,"/api/scans/"+id,token=other)[0]==404,"Assessment leaked")
        require(query("SELECT (ciphertext IS NULL)::int FROM app_v1.async_jobs WHERE scan_id='"+id+"'")=="1","Ciphertext retained")
        require(query("SELECT count(*) FROM app_v1.assessments WHERE scan_id='"+id+"'")=="1","Duplicate assessment")
        event=query("SELECT id FROM app_v1.outbox_events WHERE scan_id='"+id+"' AND event_type='ASYNC_SCAN'")
        require(query("SELECT count(*) FROM app_v1.processed_events WHERE event_id='"+event+"'")=="1","Missing consumer dedup record")
        # Redeliver exactly the same event through Kafka, not directly through the database.
        subprocess.run(["docker","compose","exec","-T","kafka","/opt/kafka/bin/kafka-console-producer.sh",
            "--bootstrap-server","localhost:9092","--topic","trustshield.scan.request.v1"],
            input=event+"\n",text=True,cwd=ROOT,check=True)
        time.sleep(3)
        require(query("SELECT count(*) FROM app_v1.processed_events WHERE event_id='"+event+"'")=="1","Duplicate consumed record")
        require(query("SELECT count(*) FROM app_v1.assessments WHERE scan_id='"+id+"'")=="1","Redelivery duplicated result")
        status,body=request(base,"/api/jobs",token=token)
        require(status==200 and any(j["id"]==id for j in json.loads(body)),"History missing")
        status,body=request(base,"/api/jobs/"+id,token=token)
        require(status==200 and json.loads(body)["state"]=="COMPLETED","Cached state invalid")
        require(request(base,"/api/jobs/"+id,token=other)[0]==404,"Cached state leaked")
        cached=subprocess.check_output(["docker","compose","exec","-T","redis","redis-cli","EXISTS","ts:async:status:"+owner+":"+id],cwd=ROOT,text=True).strip()
        require(cached=="1","Terminal status not cached")
        print("PASS: async acceptance, owner isolation, idempotency, outbox, Kafka redelivery, result persistence and input cleanup",flush=True)
        # Invalid URL reaches the worker and produces a terminal failure + dead-letter outbox.
        status,bad=submit(base,token,str(uuid4()),{"type":"URL","content":"file:///fixture"})
        require(status==202,"Invalid URL job not accepted for async validation")
        failed=poll(base,token,bad["id"])
        require(failed["state"]=="FAILED" and failed["errorCode"]=="INVALID_SCAN_INPUT","Invalid input not terminal")
        bid=str(UUID(bad["id"]))
        end=time.monotonic()+45
        while time.monotonic()<end:
            if query("SELECT count(*) FROM app_v1.outbox_events WHERE scan_id='"+bid+"' AND event_type='ASYNC_FAILED' AND published_at IS NOT NULL")=="1":break
            time.sleep(1)
        else:raise RuntimeError("Dead-letter publication not confirmed")
        require(query("SELECT (ciphertext IS NULL)::int FROM app_v1.async_jobs WHERE scan_id='"+bid+"'")=="1","Failed input retained")
        print("PASS: terminal failure, dead-letter publication and cleanup",flush=True)
        if args.outage:
            compose("stop","kafka")
            try:
                status,queued=submit(base,token,str(uuid4()),payload)
                require(status==202 and queued["state"]=="QUEUED","Broker outage rejected durable acceptance")
                require(request(base,"/api/auth/me",token=token)[0]==200,"Auth unavailable during broker outage")
                require(request(base,"/api/scans",payload,token)[0]==201,"Sync scan unavailable")
            finally:compose("up","-d","--wait","--wait-timeout","180","kafka")
            require(poll(base,token,queued["id"],150)["state"]=="COMPLETED","Broker recovery failed")
            print("PASS: broker outage, durable acceptance and recovery",flush=True)
            compose("stop","redis")
            try:
                require(request(base,"/api/jobs/"+id,token=token)[0]==200,"DB fallback failed")
                require(submit(base,token,str(uuid4()),payload)[0]==503,"Quota should fail closed")
                require(request(base,"/api/scans",payload,token)[0]==201,"Sync scan failed during cache outage")
            finally:compose("up","-d","--wait","--wait-timeout","90","redis")
            # Redis can pass its own health check before the backend client reconnects.
            recovery_key = str(uuid4())
            deadline = time.monotonic() + 30
            while True:
                status, recovered = submit(base, token, recovery_key, payload)
                if status == 202:
                    break
                require(status == 503 and time.monotonic() < deadline,
                        f"Async quota did not recover after Redis restart: HTTP {status}")
                time.sleep(1)
            require(poll(base, token, recovered["id"])["state"] == "COMPLETED",
                    "Job submitted after Redis recovery did not complete")
            print("PASS: cache fallback, fail-closed quota, sync isolation and Redis recovery",flush=True)
            compose("stop","worker")
            try:
                status,queued=submit(base,token,str(uuid4()),payload)
                require(status==202,f"Stopped worker blocked submission: HTTP {status}")
            finally:compose("up","-d","--wait","--wait-timeout","180","worker")
            require(poll(base,token,queued["id"],150)["state"]=="COMPLETED","Worker recovery failed")
            print("PASS: worker restart and queued work recovery",flush=True)
    finally:
        for t in (token,other):request(base,"/api/auth/logout",token=t,method="POST")
if __name__=="__main__":main()
