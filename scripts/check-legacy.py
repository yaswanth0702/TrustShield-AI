import subprocess
from smoke import base_url, wait_ready, request, require, account, ROOT

def main():
    base=base_url()
    wait_ready(base)
    scan_id="11111111-2222-4333-8444-555555555555"
    # Legacy records are not assigned to authenticated users or exposed by the API.
    query="""SELECT count(*) FROM public.scans s WHERE id='11111111-2222-4333-8444-555555555555'
    AND score=70 AND level='HIGH' AND kind='TEXT' AND method='heuristic-v1'
    AND (SELECT jsonb_agg(detail ORDER BY position) FROM public.scan_evidence WHERE scan_id=s.id)
      ='["Gift-card payment language","Urgent language","Upfront-fee language"]'::jsonb"""
    result=subprocess.check_output(["docker","compose","exec","-T","db","psql","-X","-At",
        "-U","trustshield","-d","trustshield","-c",query],cwd=ROOT,text=True).strip()
    require(result=="1","Legacy scan changed during migration")
    _,tokens=account(base)
    token=tokens["accessToken"]
    require(request(base,"/api/scans/"+scan_id,token=token)[0]==404,"Legacy scan exposed")
    request(base,"/api/auth/logout",token=token,method="POST")
    print("PASS: legacy scan preserved and isolated")

if __name__=="__main__":
    main()
