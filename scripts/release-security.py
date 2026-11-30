"""Non-destructive local release preflight; never prints secret values."""
import json,re,stat,subprocess
from smoke import ROOT,base_url,request,require,wait_ready,account
from urllib.parse import urlsplit
from uuid import uuid4
def main():
    env=ROOT/".env"
    require(env.is_file() and not env.is_symlink(),"Missing regular .env")
    require(stat.S_IMODE(env.stat().st_mode)&0o077==0,"Restrict .env to owner")
    p=subprocess.run(["docker","compose","config","--format","json"],cwd=ROOT,capture_output=True,text=True)
    require(p.returncode==0,"Compose config failed; check local environment")
    services=json.loads(p.stdout)["services"]
    for name,s in services.items():
        for port in s.get("ports",[]):
            require(name=="frontend" and port.get("host_ip")=="127.0.0.1","Unexpected published port: "+name)
        require(not s.get("privileged"),"Privileged service: "+name)
        for v in s.get("volumes",[]):
            require(v.get("source") not in ("/","/var/run/docker.sock"),"Unsafe mount: "+name)
    for name in ("backend","worker","inference","media","frontend"):
        require(services[name].get("read_only") and "ALL" in services[name].get("cap_drop",[]),"Missing container restrictions: "+name)
    keys=[services["backend"]["environment"].get(k,"") for k in ("AUTH_JWT_SECRET","SCAN_HMAC_SECRET","ASYNC_INPUT_KEY")]
    require(all(re.fullmatch("[0-9a-fA-F]{64}",v or "") for v in keys),"Invalid secret format")
    require(len(set(keys))==3,"Secret reuse")
    require(all(str(services["media"]["environment"].get("MEDIA_NEURAL_"+k+"_ENABLED"))=="0" for k in ("IMAGE","VOICE","FACE","VIDEO")),"Deferred model enabled")
    root=ROOT/"models/media-auth"
    require(not any(root.rglob("*.active.json")) and not any(root.rglob("*-neural.active")),"Active media registry requires review")
    base=base_url();u=urlsplit(base)
    require(u.hostname=="127.0.0.1" and u.scheme=="http","Local only")
    wait_ready(base)
    for path in ("/api/scans","/api/jobs","/api/media/jobs","/api/auth/me"):
        require(request(base,path)[0]==401,"Unauthenticated route: "+path)
    _,a=account(base);_,b=account(base);x=a["accessToken"];y=b["accessToken"];scan=None
    try:
        status,raw=request(base,"/api/scans",{"type":"TEXT","content":"Synthetic release check"},x,key=str(uuid4()))
        require(status==201,"Scan creation failed");scan=json.loads(raw)["id"]
        require(request(base,"/api/scans/"+scan,token=y)[0] in (403,404),"Cross-owner read")
        require(request(base,"/api/scans/"+scan,token=y,method="DELETE")[0] in (403,404),"Cross-owner delete")
        require(request(base,"/api/scans/"+scan,token=x)[0]==200,"Owner read failed")
    finally:
        if scan:request(base,"/api/scans/"+scan,token=x,method="DELETE")
        for token in (x,y):request(base,"/api/auth/logout",token=token,method="POST")
    print("PASS: local port isolation, secret checks, deferred model flags, unauthenticated endpoints and owner isolation. Not a penetration test.")
if __name__=="__main__":main()
