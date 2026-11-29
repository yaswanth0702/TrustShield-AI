#!/usr/bin/env python3
"""Synthetic local media queue integration; deliberately interrupts dependencies with --outage."""
import argparse,json,time,io,wave,subprocess
from uuid import uuid4
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from smoke import ROOT,base_url,account,request,require,wait_ready

def compose(*args):subprocess.run(["docker","compose",*args],cwd=ROOT,check=True)
def wav():
    out=io.BytesIO()
    with wave.open(out,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(bytes(32000))
    return out.getvalue()
def submit(base,token,key,data):
    headers={"Content-Type":"application/octet-stream","Idempotency-Key":key}
    if token:headers["Authorization"]="Bearer "+token
    req=Request(base+"/api/media/jobs",data=data,headers=headers,method="POST")
    try:
        with urlopen(req,timeout=25) as res:return res.status,json.loads(res.read())
    except HTTPError as e:return e.code,{}
def get(base,token,id):
    status,body=request(base,"/api/media/jobs/"+id,token=token)
    require(status==200,"Read job failed: "+str(status));return json.loads(body)
def poll(base,token,id,expected):
    end=time.monotonic()+120
    while time.monotonic()<end:
        job=get(base,token,id)
        if job["state"]==expected:return job
        if job["state"] in ("COMPLETED","FAILED","EXPIRED"):raise RuntimeError("Unexpected terminal state "+str(job["state"]))
        time.sleep(2)
    raise RuntimeError("Job timeout")
def sql(q):
    return subprocess.check_output(["docker","compose","exec","-T","db","psql","-X","-At","-v","ON_ERROR_STOP=1","-U","trustshield","-d","trustshield","-c",q],cwd=ROOT,text=True).strip()
def main():
    p=argparse.ArgumentParser();p.add_argument("--outage",action="store_true");a=p.parse_args()
    base=base_url();wait_ready(base);_,tokens=account(base);_,foreign=account(base);t=tokens["accessToken"];other=foreign["accessToken"];ids=[]
    try:
        require(submit(base,None,str(uuid4()),wav())[0]==401,"Anonymous upload accepted")
        if a.outage:compose("stop","worker","kafka")
        try:
            key=str(uuid4());status,j=submit(base,t,key,wav());require(status==202,"Submit failed "+str(status));id=j["id"];ids.append(id)
            status,replay=submit(base,t,key,wav());require(status==202 and replay["id"]==id,"Replay mismatch")
            require(submit(base,t,key,b"different")[0]==409,"Conflicting replay accepted")
            require(request(base,"/api/media/jobs/"+id,token=other)[0]==404,"Cross-owner read")
            require(request(base,"/api/media/jobs/"+id,token=other,method="DELETE")[0]==404,"Cross-owner delete")
            if a.outage:
                require(get(base,t,id)["state"]=="QUEUED","Job not durable while worker stopped")
                require(sql("SELECT (ciphertext IS NOT NULL AND octet_length(ciphertext)=32072 AND substring(ciphertext from 1 for 4)<>decode('52494646','hex')) FROM app_v1.media_jobs WHERE id='"+id+"'")=="t","Ciphertext missing")
                status,exp=submit(base,t,str(uuid4()),wav());require(status==202,"Second job not accepted");ids.append(exp["id"])
                require(submit(base,t,str(uuid4()),wav())[0]==429,"Per-owner queue bound failed")
                sql("UPDATE app_v1.media_jobs SET deadline=now()-interval '1 second' WHERE id='"+exp["id"]+"'")
                poll(base,t,exp["id"],"EXPIRED")
                require(sql("SELECT ciphertext IS NULL FROM app_v1.media_jobs WHERE id='"+exp["id"]+"'")=="t","Expired input retained")
                status,cancel=submit(base,t,str(uuid4()),wav());require(status==202,"Cancel fixture failed")
                require(request(base,"/api/media/jobs/"+cancel["id"],token=t,method="DELETE")[0]==204,"Queued cancellation failed")
                print("PASS: queue limit, expiry while worker stopped, queued cancellation",flush=True)
        finally:
            if a.outage:compose("up","-d","--wait","--wait-timeout","240","worker","kafka")
        done=poll(base,t,id,"COMPLETED");require(done["report"]["format"]=="WAV" and done["report"]["authenticity"]=="NOT_ASSESSED","Incorrect report")
        subprocess.run(["docker","compose","exec","-T","kafka","/opt/kafka/bin/kafka-console-producer.sh","--bootstrap-server","localhost:9092","--topic","trustshield.media.request.v1"],input=id+"\n",text=True,cwd=ROOT,check=True,timeout=30)
        time.sleep(2)
        require(get(base,t,id)["attempts"]==done["attempts"],"Duplicate event reran completed media job")
        require(sql("SELECT ciphertext IS NULL FROM app_v1.media_jobs WHERE id='"+id+"'")=="t","Input retained")
        print("PASS: durable acceptance, idempotency, owner isolation, Kafka/worker recovery and input cleanup",flush=True)
        status,j=submit(base,t,str(uuid4()),b"not a media file");require(status==202,"Invalid fixture not queued");ids.append(j["id"])
        fail=poll(base,t,j["id"],"FAILED");require(fail["errorCode"]=="UNREADABLE_MEDIA","Unexpected failure code")
        require(sql("SELECT ciphertext IS NULL FROM app_v1.media_jobs WHERE id='"+j["id"]+"'")=="t","Failed input retained")
        print("PASS: terminal validation failure and encrypted input cleanup",flush=True)
        if a.outage:
            compose("stop","media")
            try:
                status,j=submit(base,t,str(uuid4()),wav());require(status==202,"Outage submit failed");ids.append(j["id"])
                fail=poll(base,t,j["id"],"FAILED");require(fail["attempts"]==3,"Retry bound failed")
                require(sql("SELECT ciphertext IS NULL FROM app_v1.media_jobs WHERE id='"+j["id"]+"'")=="t","Outage input retained")
            finally:compose("up","-d","--wait","--wait-timeout","120","media")
            print("PASS: bounded media outage retries",flush=True)
        for id in ids:
            require(request(base,"/api/media/jobs/"+id,token=t,method="DELETE")[0]==204,"Delete failed")
            require(request(base,"/api/media/jobs/"+id,token=t)[0]==404,"Deleted job readable")
        ids.clear()
        print("PASS: job and report deletion",flush=True)
    finally:
        for id in ids:request(base,"/api/media/jobs/"+id,token=t,method="DELETE")
        for token in (t,other):request(base,"/api/auth/logout",token=token,method="POST")
if __name__=="__main__":main()
