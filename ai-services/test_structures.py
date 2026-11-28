import pytest
from concurrent.futures import ThreadPoolExecutor
from structures import BloomFilter, LRUCache, cosine, traverse, UnionFind, topological_order, AgingPriorityQueue
from threat_index import ThreatIndex, canonical_host, lookalike
from similarity import resembles_template

def test_bloom_and_exact_verification():
    bloom=BloomFilter(100)
    for i in range(100): bloom.add(str(i))
    assert all(bloom.might_contain(str(i)) for i in range(100))
    index=ThreatIndex([{"domain":"risk.example","source":"synthetic fixture"}])
    index.bloom.data[:]=b"\xff"*len(index.bloom.data)
    assert index.lookup("unknown.example") is None
    assert index.lookup("risk.example").source=="synthetic fixture"
    assert index.lookup("risk.example").domain=="risk.example"

def test_lru_and_threads():
    cache=LRUCache(2)
    cache.put("a",1);cache.put("b",2)
    assert cache.get("a")==1
    cache.put("c",3)
    assert cache.get("b") is None
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda i:cache.put(str(i),i),range(100)))
    assert len(cache.data)==2

def test_reference_host():
    assert canonical_host("EXAMPLE.COM.")=="example.com"
    assert canonical_host("bücher.example")=="xn--bcher-kva.example"
    assert canonical_host("::1")=="::1"
    with pytest.raises(ValueError):canonical_host("bad..example")
    assert lookalike("paypa1.com")
    assert not lookalike("paypal.com")
    assert not lookalike("login.paypal.com")
    assert not lookalike("paypa1.example")

def test_cosine_and_templates():
    assert cosine({},{"x":1})==0
    assert cosine({"x":2},{"x":3})==pytest.approx(1)
    assert cosine({"x":1},{"y":1})==0
    assert resembles_template("Your account has been suspended confirm your identity immediately to restore access")
    assert not resembles_template("account access")

def test_graph_limits_and_components():
    graph={"a":["b","c"],"b":["a","d"],"c":["d"],"d":[]}
    assert traverse(graph,"a")[0]==["a","b","c","d"]
    assert set(traverse(graph,"a",depth_first=True)[0])==set(graph)
    assert traverse(graph,"a",depth_limit=0)==(["a"],False)
    assert traverse(graph,"a",node_limit=1)[1]
    assert traverse({"a":["a"]*100},"a",edge_limit=2)[1]
    uf=UnionFind(graph)
    assert uf.union("a","b") and uf.union("b","c")
    assert not uf.union("a","c")
    assert uf.find("a")==uf.find("c")!=uf.find("d")

def test_topological_and_heap():
    order=topological_order({"risk":["text","url"],"text":[],"url":[]})
    assert order[-1]=="risk"
    with pytest.raises(ValueError):topological_order({"a":["b"],"b":["a"]})
    with pytest.raises(ValueError):topological_order({"a":["missing"]})
    queue=AgingPriorityQueue(3,quantum=1)
    assert queue.push("old",5,0)
    assert queue.push("new",0,6)
    assert queue.push("later",0,6)
    assert not queue.push("overflow",0,7)
    assert [queue.pop(),queue.pop(),queue.pop(),queue.pop()]==["old","new","later",None]

def test_snapshot_missing_and_invalid(tmp_path):
    assert ThreatIndex.load(tmp_path/"missing").lookup("risk.example") is None
    path=tmp_path/"bad.json";path.write_text('{"version":2,"records":[]}')
    with pytest.raises(ValueError):ThreatIndex.load(path)

def test_expiry_checked_even_on_cached_hit():
    from datetime import datetime, timedelta, timezone
    now=[datetime(2026,1,1,tzinfo=timezone.utc)]
    index=ThreatIndex([{"domain":"risk.example","source":"fixture"}],expires_at=now[0]+timedelta(seconds=1),clock=lambda:now[0])
    assert index.lookup("risk.example") is not None
    now[0]+=timedelta(seconds=1)
    assert index.lookup("risk.example") is None
