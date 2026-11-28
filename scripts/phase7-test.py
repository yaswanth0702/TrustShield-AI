#!/usr/bin/env python3
"""Verify live DSA paths against the local authenticated preview."""
import json
from smoke import base_url, wait_ready, account, request, require

def main():
    base=base_url()
    wait_ready(base)
    _,tokens=account(base)
    token=tokens["accessToken"]
    fixtures=[
        ("TEXT","GIFT CARD! gift card; ＧＩＦＴ CARD",25,"Gift-card payment language"),
        ("TEXT","Your account has been suspended confirm your identity immediately to restore access",15,"Similarity to an illustrative scam message template; verify context"),
        ("URL","https://paypa1.com",25,"Hostname spelling resembles a protected reference domain; verify independently"),
        ("URL","https://paypal.com",0,None),
    ]
    for kind,content,score,evidence in fixtures:
        status,body=request(base,"/api/scans",{"type":kind,"content":content},token)
        require(status==201,"Scan returned "+str(status))
        result=json.loads(body)
        require(result["score"]==score and result["method"]=="heuristic-v2","Unexpected DSA result")
        if evidence:
            require(result["evidence"].count(evidence)==1,"Expected unique evidence missing")
        else:
            require(not result["evidence"],"Unexpected evidence; check local threat snapshot")
        status,stored=request(base,"/api/scans/"+result["id"],token=token)
        require(status==200 and json.loads(stored)==result,"Persisted assessment differs")
    request(base,"/api/auth/logout",token=token,method="POST")
    print("PASS: Unicode phrase matching, evidence deduplication, template cosine similarity, domain edit distance and persistence")
if __name__=="__main__":main()
