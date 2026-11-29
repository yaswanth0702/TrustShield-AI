#!/usr/bin/env python3
"""Local graph integration; synthetic reviewed identifiers, optional dependency outage."""
import argparse
import json
import subprocess
import time
from uuid import uuid4
from smoke import ROOT,base_url,wait_ready,account,request,require

def compose(*args):
    subprocess.run(["docker","compose",*args],cwd=ROOT,check=True)
def sql(statement):
    return subprocess.check_output(["docker","compose","exec","-T","db","psql","-X","-At","-v","ON_ERROR_STOP=1",
        "-U","trustshield","-d","trustshield","-c",statement],cwd=ROOT,text=True).strip()
def review(base,token,scan,entities,reviewed=True):
    status,body=request(base,"/api/graph/scans/"+scan,{"reviewed":reviewed,"entities":entities},token,method="PUT")
    return status,json.loads(body)
def read(base,token,query=""):
    status,body=request(base,"/api/graph"+query,token=token)
    require(status==200,"Graph HTTP "+str(status))
    return json.loads(body)
def poll(base,token,rev,query="",timeout=120):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        graph=read(base,token,query)
        if graph["status"]=="READY" and graph["revision"]>=rev:return graph
        time.sleep(3)
    raise RuntimeError("Graph projection timed out")
def scan(base,token):
    status,body=request(base,"/api/scans",{"type":"TEXT","content":"Act now and pay an upfront fee using a gift card."},token)
    require(status==201,"Fixture scan failed")
    return json.loads(body)["id"]
def main():
    p=argparse.ArgumentParser();p.add_argument("--outage",action="store_true");args=p.parse_args()
    base=base_url();wait_ready(base)
    _,a=account(base);_,b=account(base);token=a["accessToken"];other=b["accessToken"]
    def entity(kind,value):return {"kind":kind,"value":value}
    domain="graph-"+uuid4().hex+".invalid"
    template="synthetic-template-"+uuid4().hex
    d=entity("DOMAIN",domain);t=entity("TEMPLATE",template)
    try:
        require(request(base,"/api/graph")[0]==401,"Anonymous graph access")
        require(read(base,token)["nodes"]==[],"New owner graph not empty")
        x,y,z=[scan(base,token) for _ in range(3)];foreign=scan(base,other)
        require(review(base,other,x,[d])[0]==404,"Foreign scan review accepted")
        require(review(base,token,x,[d],False)[0]==400,"Unreviewed association accepted")
        require(review(base,token,x,[entity("DOMAIN","https://example.invalid/path")])[0]==400,"URL accepted as domain")
        require(review(base,token,x,[d,d,d,d])[0]==400,"Too many identifiers accepted")
        for sid,items in [(x,[d,t]),(y,[entity("DOMAIN",domain.upper()+"."),d]),(z,[t])]:
            status,result=review(base,token,sid,items);require(status==202,"Review failed")
        rev=result["revision"]
        graph=poll(base,token,rev,"?start="+x+"&depth=4&strategy=BFS")
        require(len(graph["edges"])==4 and len(graph["nodes"])==5,"Incorrect graph")
        require(len(graph["clusters"])==1 and set(graph["clusters"][0]["scanIds"])=={x,y,z},"Incorrect cluster")
        require(len(graph["related"])==2 and all(r["similarity"]==.5 for r in graph["related"]),"Incorrect overlap")
        require(domain not in json.dumps(graph) and template not in json.dumps(graph),"Raw identifier leaked")
        dfs=read(base,token,"?start="+x+"&depth=2&strategy=DFS")
        bfs=read(base,token,"?start="+x+"&depth=2&strategy=BFS")
        require(set(dfs["traversal"])==set(bfs["traversal"]),"Different bounded node sets")
        require(read(base,token,"?start="+x+"&depth=1")["truncated"],"Hop cap missing")
        require(request(base,"/api/graph?depth=5",token=token)[0]==400,"Invalid depth accepted")
        status,res=review(base,other,foreign,[d]);require(status==202,"Second owner review failed")
        isolated=poll(base,other,res["revision"])
        require(len(isolated["nodes"])==2 and isolated["clusters"]==[],"Foreign links leaked")
        require(not set(n["id"] for n in graph["nodes"]) & set(n["id"] for n in isolated["nodes"]),"Owner fingerprints shared")
        status,res=review(base,token,z,[t]);require(status==202 and res["revision"]==rev,"Identical review changed revision")
        print("PASS: reviewed links, normalization, deduplication, BFS/DFS, Jaccard, clusters, owner isolation",flush=True)
        status,profile=request(base,"/api/auth/me",token=token);require(status==200,"Profile unavailable")
        owner=json.loads(profile)["id"]
        event=sql("SELECT id FROM app_v1.graph_events WHERE owner_id='"+owner+"' AND revision="+str(rev))
        require(event!="","Graph event missing")
        subprocess.run(["docker","compose","exec","-T","kafka","/opt/kafka/bin/kafka-console-producer.sh","--bootstrap-server","localhost:9092","--topic","trustshield.graph.review.v1"],input=event+"\n",text=True,cwd=ROOT,check=True)
        time.sleep(3)
        require(len(read(base,token)["edges"])==4,"Duplicate delivery changed graph")
        require(request(base,"/api/scans/"+y,token=token,method="DELETE")[0]==204,"Delete failed")
        g=read(base,token)
        require(all(n["id"]!=y for n in g["nodes"]),"Deleted scan returned during projection lag")
        g=poll(base,token,rev+1)
        require(len(g["edges"])==3 and all(n["id"]!=y for n in g["nodes"]),"Delete not projected")
        status,res=review(base,token,z,[]);require(status==202,"Clear failed")
        g=poll(base,token,res["revision"]);require(len(g["edges"])==2 and not g["clusters"],"Clear not projected")
        print("PASS: Kafka redelivery, deletion fencing, reviewed link removal",flush=True)
        if args.outage:
            compose("stop","neo4j")
            try:
                g=read(base,token);require(g["status"]=="UNAVAILABLE" and not g["nodes"],"Outage not explicit")
                status,res=review(base,token,z,[t]);require(status==202,"Durable review rejected during outage")
                scan(base,token)
            finally:compose("up","-d","--wait","--wait-timeout","240","neo4j")
            g=poll(base,token,res["revision"]);require(len(g["edges"])==3,"Neo4j recovery failed")
            print("PASS: Neo4j outage, durable review and scan isolation",flush=True)
        status,res=request(base,"/api/graph/rebuild",token=token,method="POST")
        require(status==202,"Rebuild failed")
        poll(base,token,json.loads(res)["revision"])
        print("PASS: explicit graph rebuild",flush=True)
    finally:
        for token in (token,other):request(base,"/api/auth/logout",token=token,method="POST")
if __name__=="__main__":main()
