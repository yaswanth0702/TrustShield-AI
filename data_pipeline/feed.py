"""Import an operator-authorized URLhaus HOST file. Never download payloads or dereference indicators."""
import argparse
from datetime import datetime,timedelta,timezone
import ipaddress
import json
import os
from pathlib import Path
import re
import tempfile
from .acquire import digest

def parse_timestamp(value):
    dt=datetime.fromisoformat(value.replace("Z","+00:00"))
    if dt.tzinfo is None:raise ValueError("Timezone required")
    return dt.astimezone(timezone.utc)

def import_hosts(path,output,as_of,now=None):
    now=now or datetime.now(timezone.utc)
    observed=parse_timestamp(as_of)
    expiry=observed+timedelta(hours=24)
    if observed>now or expiry<=now:raise ValueError("Hostfile is stale or future-dated")
    path=Path(path);output=Path(output)
    if path.stat().st_size>16*1024*1024:raise ValueError("Feed too large")
    original=digest(path)
    domains=set()
    with path.open(encoding="utf-8-sig") as file:
        for line in file:
            fields=line.split("#",1)[0].split()
            if not fields:continue
            if len(fields)!=2 or fields[0] not in ("127.0.0.1","0.0.0.0"):
                raise ValueError("Unexpected hostfile row")
            domain=fields[1].lower().removesuffix(".")
            if domain in ("localhost","localhost.localdomain","local","broadcasthost"):continue
            try:ipaddress.ip_address(domain)
            except ValueError:pass
            else:raise ValueError("IP is not a hostname reference")
            if len(domain)>253 or "." not in domain or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",label) for label in domain.split(".")):
                raise ValueError("Invalid hostname in feed")
            domains.add(domain)
            if len(domains)>100000:raise ValueError("Too many domains")
    if digest(path)!=original:raise ValueError("Feed changed during import")
    if not domains:raise ValueError("Empty feed")
    snapshot={"version":2,"source":"URLhaus hostfile","source_url":"https://urlhaus.abuse.ch/api/","source_sha256":original,
              "observed_at":observed.isoformat(),"expires_at":expiry.isoformat(),
              "records":[{"domain":d,"source":"URLhaus hostfile"} for d in sorted(domains)]}
    output.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with tempfile.NamedTemporaryFile("w",dir=output.parent,encoding="utf-8",delete=False) as file:
        tmp=Path(file.name)
        try:
            json.dump(snapshot,file,separators=(",",":"));file.write("\n");file.flush()
            if tmp.stat().st_size>16*1024*1024:raise ValueError("Snapshot too large")
            # Host references are public data, not credentials or raw user content.
            tmp.chmod(0o644)
            os.replace(tmp,output)
        finally:
            tmp.unlink(missing_ok=True)
    return len(domains)

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("hostfile",type=Path)
    p.add_argument("--as-of",required=True,help="Actual provider snapshot time, ISO8601 with offset")
    p.add_argument("--output",type=Path,default=Path("models/threat-domains.json"))
    p.add_argument("--terms-reviewed",action="store_true",required=True)
    a=p.parse_args()
    print(f"Imported {import_hosts(a.hostfile,a.output,a.as_of)} host references; restart inference to load.")
if __name__=="__main__":main()
