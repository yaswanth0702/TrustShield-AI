"""Default local registration/profile regression; no real email sent."""
import json
from uuid import uuid4
from smoke import base_url,wait_ready,request,require

def main():
    base=base_url();wait_ready(base)
    status,body=request(base,"/api/auth/options")
    require(status==200 and json.loads(body)["emailEnabled"] is False,"Run on default local Compose")
    p="Fixture-"+str(uuid4())
    data={"email":str(uuid4())+"@example.invalid","password":p,"confirmPassword":p,"fullName":"Local Tester","acceptTerms":True}
    for invalid in [{"acceptTerms":False},{"confirmPassword":"different"},{"fullName":"  "}]:
        require(request(base,"/api/auth/register",data|invalid)[0]==400,"Invalid registration accepted")
    require(request(base,"/api/auth/register",data)[0]==201,"Registration failed")
    require(request(base,"/api/auth/register",data)[0]==409,"Duplicate accepted")
    status,body=request(base,"/api/auth/login",{"email":data["email"],"password":p})
    require(status==200,"Login failed")
    token=json.loads(body)["accessToken"]
    status,body=request(base,"/api/auth/me",token=token)
    require(status==200 and json.loads(body)["fullName"]=="Local Tester" and not json.loads(body)["emailVerified"],"Profile mismatch")
    status,body=request(base,"/api/auth/me",{"fullName":"Updated Tester"},token,method="PATCH")
    require(status==200 and json.loads(body)["fullName"]=="Updated Tester","Profile update failed")
    require(request(base,"/api/auth/me",{"fullName":"Unauthorized"},method="PATCH")[0]==401,"Anonymous update accepted")
    require(request(base,"/api/auth/code",{"email":data["email"],"purpose":"RESET"})[0]==503,"Email should be disabled")
    require(request(base,"/api/auth/logout",token=token,method="POST")[0]==204,"Logout failed")
    print("PASS: registration details, terms, password confirmation, duplicate prevention, profile, authorization, disabled mail and logout")
if __name__=="__main__":main()
