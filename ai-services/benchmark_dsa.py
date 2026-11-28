"""Reproducible synthetic engineering benchmark, not fraud accuracy."""
import argparse
import json
import platform
import random
import time
from structures import AgingPriorityQueue
from algorithms import PhraseMatcher
from threat_index import ThreatIndex

def timed(fn):
    start=time.perf_counter()
    value=fn()
    return value,round((time.perf_counter()-start)*1000,3)

def run(n):
    rng=random.Random(42)
    domains=[f"domain{i}.example" for i in range(n)]
    index,build=timed(lambda:ThreatIndex([{"domain":d,"source":"synthetic"} for d in domains]))
    queries=[domains[rng.randrange(n)] for _ in range(n)]+[f"absent{i}.example" for i in range(n)]
    rng.shuffle(queries)
    hits,lookup=timed(lambda:sum(index.lookup(q) is not None for q in queries))
    assert hits==n
    _,exact_only=timed(lambda:sum(q in index.records for q in queries))
    false_hits=sum(index.bloom.might_contain(f"absent{i}.example") for i in range(n))
    patterns=[f"phrase {i}" for i in range(min(n,1000))]
    matcher,automaton=timed(lambda:PhraseMatcher(patterns))
    _,matching=timed(lambda:[matcher.find("phrase 1 and phrase 9") for _ in range(n)])
    def heap_work():
        q=AgingPriorityQueue(n)
        for i in range(n):assert q.push(i,i%11,i/1000)
        for _ in range(n):assert q.pop() is not None
    _,heap=timed(heap_work)
    return {"platform":platform.platform(),"python":platform.python_version(),"seed":42,"synthetic_records":n,
        "index_build_ms":build,"verified_lookups":len(queries),"lookup_ms":lookup,"dict_only_lookup_ms":exact_only,
        "bloom_false_positives":false_hits,"bloom_negative_queries":n,"bloom_bytes":len(index.bloom.data),
        "phrase_patterns":len(patterns),"automaton_build_ms":automaton,"phrase_scans":n,"phrase_scan_ms":matching,
        "heap_push_pop_ms":heap,"note":"Synthetic local microbenchmark, not API throughput or model accuracy."}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--size",type=int,default=10000)
    args=parser.parse_args()
    if not 1<=args.size<=100000:parser.error("size must be 1..100000")
    print(json.dumps(run(args.size),indent=2))
