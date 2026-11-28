#!/usr/bin/env python3
"""Local authentication, session, ownership and RBAC regression."""
import json
import concurrent.futures
import subprocess
from uuid import UUID, uuid4
from smoke import base_url, wait_ready, request, require, account, ROOT

def check(base,path,expected,payload=None,token=None,method=None,key=None):
    status,body=request(base,path,payload,token,method,key)
    require(status==expected,f"{path}: expected {expected}, got {status}")
    return json.loads(body) if body and status<300 else None

def sql(query):
    subprocess.run(["docker","compose","exec","-T","db","psql","-X","-v","ON_ERROR_STOP=1",
        "-U","trustshield","-d","trustshield","-c",query],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)

def main():
    base=base_url()
    wait_ready(base)
    check(base,"/api/scans",401)
    check(base,"/api/auth/me",401,token="invalid.token.value")
    c1,t1=account(base)
    c2,t2=account(base)
    a,b=t1["accessToken"],t2["accessToken"]
    p1=check(base,"/api/auth/me",200,token=a)
    p2=check(base,"/api/auth/me",200,token=b)
    require(p1["role"]==p2["role"]=="USER","Registration assigned privileged role")
    check(base,"/api/auth/register",409,c1)
    check(base,"/api/auth/register",400,{"email":str(uuid4())+"@example.invalid","password":"short"})
    check(base,"/api/auth/login",401,{"email":c1["email"],"password":"Wrong-password-123"})
    check(base,"/api/admin/status",403,token=a)
    check(base,"/api/analyst/status",403,token=a)
    key=str(uuid4())
    payload={"type":"TEXT","content":"act now and pay an upfront fee using a gift card"}
    s1=check(base,"/api/scans",201,payload,a,key=key)
    s2=check(base,"/api/scans",201,payload,b,key=key)
    require(s1["id"]!=s2["id"],"Idempotency not owner scoped")
    path="/api/scans/"+s1["id"]
    check(base,path,404,token=b)
    check(base,path,404,token=b,method="DELETE")
    require(all(x["id"]!=s1["id"] for x in check(base,"/api/scans",200,token=b)),"History leaks another owner")
    check(base,path,200,token=a)
    check(base,path,204,token=a,method="DELETE")
    check(base,path,404,token=a)
    check(base,"/api/scans",409,payload,a,key=key)
    print("PASS: registration, login, role denial, owner isolation, scoped idempotency and deletion",flush=True)

    rotated=check(base,"/api/auth/refresh",200,{"refreshToken":t1["refreshToken"]})
    require(rotated["refreshToken"]!=t1["refreshToken"],"Refresh token not rotated")
    check(base,"/api/auth/me",200,token=rotated["accessToken"])
    check(base,"/api/auth/refresh",401,{"refreshToken":t1["refreshToken"]})
    check(base,"/api/auth/me",401,token=rotated["accessToken"])
    check(base,"/api/auth/refresh",401,{"refreshToken":rotated["refreshToken"]})
    check(base,"/api/auth/logout",204,token=b,method="POST")
    check(base,"/api/auth/me",401,token=b)
    check(base,"/api/auth/refresh",401,{"refreshToken":t2["refreshToken"]})
    print("PASS: refresh rotation, replay revocation, access-token revocation and logout",flush=True)

    # Promote only this disposable local fixture through trusted DB admin access.
    uid=str(UUID(p2["id"]))
    elevated=check(base,"/api/auth/login",200,c2)["accessToken"]
    try:
        sql("UPDATE app_v1.users SET role='ANALYST' WHERE id='"+uid+"'")
        check(base,"/api/analyst/status",200,token=elevated)
        check(base,"/api/admin/status",403,token=elevated)
        sql("UPDATE app_v1.users SET role='ADMIN' WHERE id='"+uid+"'")
        check(base,"/api/admin/status",200,token=elevated)
        sql("UPDATE app_v1.users SET status='DISABLED' WHERE id='"+uid+"'")
        check(base,"/api/auth/me",401,token=elevated)
    finally:
        sql("UPDATE app_v1.users SET role='USER',status='ACTIVE' WHERE id='"+uid+"'")
        sql("UPDATE app_v1.sessions SET revoked_at=now() WHERE user_id='"+uid+"' AND revoked_at IS NULL")
    # Concurrent reuse is intentionally fail-closed: one rotation succeeds, replay revokes both.
    _,parallel=account(base)
    refresh_payload={"refreshToken":parallel["refreshToken"]}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        outcomes=list(pool.map(lambda _:request(base,"/api/auth/refresh",refresh_payload),range(2)))
    require(sorted(status for status,_ in outcomes)==[200,401],"Concurrent rotation did not yield one winner")
    winner=json.loads(next(body for status,body in outcomes if status==200))
    check(base,"/api/auth/me",401,token=winner["accessToken"])
    print("PASS: concurrent refresh replay revokes session",flush=True)
    rate={"email":str(uuid4())+"@example.invalid","password":"Wrong-password-123"}
    for _ in range(8):check(base,"/api/auth/login",401,rate)
    check(base,"/api/auth/login",429,rate)
    print("PASS: live role checks, disabled accounts and login rate limiting",flush=True)

if __name__=="__main__":
    main()
