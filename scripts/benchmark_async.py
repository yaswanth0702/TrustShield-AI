"""Small local benchmark, not a production capacity test."""
import argparse
import concurrent.futures
import json
import math
import time
from uuid import uuid4
from smoke import base_url,wait_ready,account,request,require

def summary(values):
    ordered=sorted(values)
    return {k:round(ordered[max(0,math.ceil(len(ordered)*q)-1)]*1000,3) for k,q in [("p50_ms",.5),("p95_ms",.95),("max_ms",1)]}
def main():
    p=argparse.ArgumentParser();p.add_argument("--count",type=int,default=10);p.add_argument("--workers",type=int,default=4);a=p.parse_args()
    if not 1<=a.workers<=10:p.error("workers must be 1..10")
    if not 1<=a.count<=20:p.error("count must be 1..20 (local quota)")
    base=base_url();wait_ready(base);_,tokens=account(base);token=tokens["accessToken"]
    start=time.monotonic()
    def submit(i):
        sent=time.monotonic()
        status,body=request(base,"/api/jobs",{"type":"TEXT","content":"Act now and pay an upfront fee using a gift card. Fixture "+str(i)},token,key=str(uuid4()))
        require(status==202,"Job rejected: "+str(status))
        return json.loads(body)["id"],sent,time.monotonic()-sent
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
            records=list(pool.map(submit,range(a.count)))
        pending={id:sent for id,sent,_ in records};end_to_end=[]
        deadline=time.monotonic()+120
        while pending and time.monotonic()<deadline:
            for id,sent in list(pending.items()):
                status,body=request(base,"/api/jobs/"+id,token=token)
                require(status==200,"Status unavailable")
                state=json.loads(body)["state"]
                if state=="COMPLETED":
                    end_to_end.append(time.monotonic()-sent);del pending[id]
                elif state in ("FAILED","EXPIRED","CANCELLED"):raise RuntimeError("Job failed")
            if pending:time.sleep(.25)
        require(not pending,"Timed out")
        print(json.dumps({"jobs":a.count,"submission_workers":a.workers,"acceptance":summary([v for _,_,v in records]),"observed_end_to_end":summary(end_to_end),"elapsed_seconds":round(time.monotonic()-start,3),"note":"Local synthetic text workload; observed completion includes polling delay."},indent=2))
    finally:request(base,"/api/auth/logout",token=token,method="POST")
if __name__=="__main__":main()
