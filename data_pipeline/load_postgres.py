"""Optional local load-test table. Does not write any app_v1 tables."""
import argparse
import csv
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
CMD=["docker","compose","exec","-T","db","psql","-X","-v","ON_ERROR_STOP=1","-U","trustshield","-d","trustshield"]

DDL="""CREATE SCHEMA IF NOT EXISTS loadtest;
CREATE TABLE IF NOT EXISTS loadtest.synthetic_scans (
 id uuid PRIMARY KEY,
 kind varchar(8) NOT NULL CHECK(kind IN ('TEXT','URL','SMS')),
 score smallint NOT NULL CHECK(score BETWEEN 0 AND 100),
 created_at timestamptz NOT NULL,
 fixture boolean NOT NULL CHECK(fixture)
);
CREATE INDEX IF NOT EXISTS synthetic_scans_created_idx ON loadtest.synthetic_scans(created_at DESC,id);"""

def main():
    p=argparse.ArgumentParser()
    p.add_argument("csv_file",type=Path)
    p.add_argument("--local-load",action="store_true",required=True)
    a=p.parse_args()
    with a.csv_file.open(newline="") as source:
        if next(csv.reader(source),None)!=["id","kind","score","created_at","fixture"]:
            raise ValueError("Unexpected synthetic CSV header")
    subprocess.run(CMD+["-c",DDL],cwd=ROOT,check=True)
    # Fixed SQL and raw stdin; no interpolated file path or user commands.
    # A duplicate key fails the entire COPY, preserving existing rows.
    with a.csv_file.open("rb") as source:
        subprocess.run(CMD+["-c","COPY loadtest.synthetic_scans(id,kind,score,created_at,fixture) FROM STDIN WITH (FORMAT csv, HEADER true)"],cwd=ROOT,stdin=source,check=True)
    subprocess.run(CMD+["-c","SELECT count(*) AS synthetic_rows FROM loadtest.synthetic_scans"],cwd=ROOT,check=True)
if __name__=="__main__":main()
