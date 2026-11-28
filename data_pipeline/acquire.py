"""Download only explicitly catalogued HTTPS UCI archives; extract one known member."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tempfile
from datetime import datetime, timezone
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
import zipfile

CATALOG=json.loads(Path(__file__).with_name("sources.json").read_text())
MAX_ARCHIVE=32*1024*1024
MAX_MEMBER=128*1024*1024

def digest(path):
    sha=hashlib.sha256()
    with Path(path).open("rb") as file:
        for chunk in iter(lambda:file.read(1024*1024),b""):sha.update(chunk)
    return sha.hexdigest()

class UciRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        p=urlsplit(newurl)
        if p.scheme!="https" or p.hostname!="archive.ics.uci.edu" or p.username or p.password or p.port not in (None,443):
            raise ValueError("Unexpected download redirect")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def bounded_copy(source,dest,limit):
    total=0
    while True:
        block=source.read(1024*1024)
        if not block:break
        total+=len(block)
        if total>limit:raise ValueError("File exceeds size limit")
        dest.write(block)
    return total

def extract_member(archive,dest,member):
    with zipfile.ZipFile(archive) as z:
        candidates=[i for i in z.infolist() if not i.is_dir() and PurePosixPath(i.filename).name==member]
        if len(candidates)!=1:raise ValueError("Expected exactly one dataset file")
        info=candidates[0]
        if info.file_size>MAX_MEMBER:raise ValueError("Extracted member exceeds size limit")
        # Never extract arbitrary ZIP paths; copy selected bytes to a fixed destination.
        with z.open(info) as src,Path(dest).open("xb") as out:
            bounded_copy(src,out,MAX_MEMBER)

def fetch(kind,root):
    source=CATALOG[kind]
    if "download" not in source:raise ValueError("Manual licensed download required")
    target=Path(root)/kind
    target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if target.exists():
        metadata=json.loads((target/"acquisition.json").read_text())
        if metadata["source_url"]!=source["download"] or digest(target/source["member"])!=metadata["file_sha256"]:
            raise ValueError("Existing download does not match manifest")
        return target/source["member"]
    with tempfile.TemporaryDirectory(prefix=".download-",dir=target.parent) as tmp:
        temp=Path(tmp);archive=temp/"archive.zip";stage=temp/"stage";stage.mkdir(mode=0o700)
        req=Request(source["download"],headers={"User-Agent":"TrustShield-research/1.0"})
        with build_opener(UciRedirect()).open(req,timeout=60) as response,archive.open("xb") as out:
            if urlsplit(response.geturl()).hostname!="archive.ics.uci.edu":raise ValueError("Unexpected source")
            bounded_copy(response,out,MAX_ARCHIVE)
        dest=stage/source["member"]
        extract_member(archive,dest,source["member"])
        meta={"source_url":source["download"],"downloaded_at":datetime.now(timezone.utc).isoformat(),
              "archive_sha256":digest(archive),"file_sha256":digest(dest),"license":source["license"]}
        (stage/"acquisition.json").write_text(json.dumps(meta,indent=2)+"\n")
        stage.rename(target)
    return target/source["member"]

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("kind",choices=["sms","url","all"])
    p.add_argument("--root",type=Path,default=Path("data/raw"))
    args=p.parse_args()
    for kind in (["sms","url"] if args.kind=="all" else [args.kind]):
        print(f"Acquired {kind}: {fetch(kind,args.root)}")
if __name__=="__main__":main()
