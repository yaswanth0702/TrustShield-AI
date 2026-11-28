"""Streaming synthetic load records. Never training data or real user accounts."""
import argparse
import csv
import os
from pathlib import Path
import random
import uuid
from datetime import datetime,timedelta,timezone

def generate(path,count,seed=42):
    if not 1<=count<=10_000_000:raise ValueError("count must be 1..10000000")
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    rng=random.Random(seed)
    start=datetime(2026,1,1,tzinfo=timezone.utc)
    with path.open("x",newline="",encoding="utf-8") as file:
        writer=csv.writer(file)
        writer.writerow(["id","kind","score","created_at","fixture"])
        for i in range(count):
            writer.writerow([str(uuid.UUID(int=i+1)),rng.choice(("TEXT","URL","SMS")),rng.randrange(101),
                             (start+timedelta(seconds=i)).isoformat(),"true"])
    return count

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("--count",type=int,default=10000)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--output",type=Path,default=Path("data/synthetic/scans.csv"))
    a=p.parse_args()
    print(f"Generated {generate(a.output,a.count,a.seed)} synthetic rows: {a.output}")
if __name__=="__main__":main()
