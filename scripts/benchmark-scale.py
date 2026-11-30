"""Opt-in synthetic PostgreSQL index benchmark; no actual user data touched."""
import argparse,json,subprocess,time
from smoke import ROOT
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--rows",type=int,default=100000)
    p.add_argument("--allow-large",action="store_true")
    a=p.parse_args()
    if not 1<=a.rows<=10000000 or (a.rows>100000 and not a.allow_large):p.error("1..10000000; --allow-large required over 100000; check disk/RAM")
    sql=f"""
    SET statement_timeout='15min';
    CREATE TEMP TABLE bench_scans(id bigint PRIMARY KEY,owner_id integer NOT NULL,created_at timestamp NOT NULL,risk smallint NOT NULL);
    INSERT INTO bench_scans SELECT i,(i%10000)::integer,timestamp '2026-01-01'+i*interval '1 second',(i%101)::smallint FROM generate_series(1,{a.rows}) i;
    CREATE INDEX ON bench_scans(owner_id,created_at DESC,id DESC);
    ANALYZE bench_scans;
    SELECT json_build_object('rows',count(*),'bytes',pg_total_relation_size('bench_scans')) FROM bench_scans;
    EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) SELECT id,risk,created_at FROM bench_scans WHERE owner_id=42 ORDER BY created_at DESC,id DESC LIMIT 20;
    """
    start=time.monotonic()
    r=subprocess.run(["docker","compose","exec","-T","db","psql","-X","-v","ON_ERROR_STOP=1","-At","-U","trustshield","-d","trustshield"],cwd=ROOT,input=sql,text=True,capture_output=True,timeout=1800)
    if r.returncode:raise SystemExit("Benchmark failed: "+r.stderr)
    print(r.stdout);print(json.dumps({"elapsed_seconds":round(time.monotonic()-start,3),"note":"Temporary synthetic metadata; not actual application schema or API throughput. Table drops at disconnect."}))
if __name__=="__main__":main()
