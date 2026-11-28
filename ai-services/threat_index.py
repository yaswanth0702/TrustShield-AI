"""Offline reference lookup. A Bloom hit alone is never evidence."""
from dataclasses import dataclass
import ipaddress
import json
import re
from pathlib import Path
from structures import BloomFilter, LRUCache
from algorithms import edit_distance

# Reference spellings only, not an allowlist or evidence of safety.
PROTECTED_DOMAINS = ("google.com", "microsoft.com", "paypal.com", "apple.com", "amazon.com")

def canonical_host(host):
    if not host or any(ord(ch)<33 or ord(ch)==127 for ch in host):
        raise ValueError("Invalid hostname")
    host = host.removesuffix(".").lower()
    try:
        return ipaddress.ip_address(host).compressed
    except ValueError:
        pass
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValueError("Invalid hostname") from exc
    if len(host)>253 or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",label)
                               for label in host.split(".")):
        raise ValueError("Invalid hostname")
    return host

def lookalike(host, references=PROTECTED_DOMAINS):
    # Bounded edit distance over the last two labels only. Not a public suffix parser.
    # Only compare simple reference domains with the same suffix; exact/subdomain matches are neutral.
    labels = host.split(".")
    if len(labels)<2 or "xn--" in labels[-2]:
        return False
    candidate, suffix = labels[-2:]
    if len(candidate)<5 or len(candidate)>32:
        return False
    for reference in references:
        brand, ending = reference.split(".")
        if suffix==ending and candidate!=brand and abs(len(candidate)-len(brand))<=1:
            if edit_distance(candidate,brand)==1:
                return True
    return False

@dataclass(frozen=True)
class Reference:
    domain: str
    source: str

class ThreatIndex:
    def __init__(self, records):
        self.records = {}
        if len(records)>100_000:
            raise ValueError("Too many reference domains")
        for item in records:
            domain = canonical_host(item["domain"])
            source = item["source"]
            if not isinstance(source,str) or not 1<=len(source)<=100 or any(ord(c)<32 for c in source):
                raise ValueError("Invalid provenance")
            if domain in self.records:
                raise ValueError("Duplicate reference domain")
            self.records[domain] = Reference(domain,source)
        self.bloom=BloomFilter(max(1,len(self.records)))
        for domain in self.records:
            self.bloom.add(domain)
        self.cache=LRUCache(256)

    def lookup(self, host):
        if not self.bloom.might_contain(host):
            return None
        # Exact verification is mandatory. Never cache unknown/user-submitted domains.
        known=self.records.get(host)
        if known is None:
            return None
        cached=self.cache.get(known.domain)
        if cached is not None:
            return cached
        self.cache.put(known.domain,known)
        return known

    @classmethod
    def load(cls,path):
        source=Path(path)
        if not source.exists():
            return cls([])
        if source.stat().st_size>16*1024*1024:
            raise ValueError("Reference snapshot too large")
        data=json.loads(source.read_text(encoding="utf-8"))
        if not isinstance(data,dict) or data.get("version")!=1 or not isinstance(data.get("records"),list):
            raise ValueError("Invalid reference snapshot")
        return cls(data["records"])
