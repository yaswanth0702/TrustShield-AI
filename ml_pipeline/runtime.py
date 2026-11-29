"""Portable JSON inference shared by training and the isolated detector.
No pickle, remote URLs, or dependency on sklearn at serving time.
"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import struct
from data_pipeline.features import redact_text, url_features

FEATURES = ("url_length","host_length","host_labels","path_length","query_length","digit_count",
            "hyphens","at_count","percent_count","https","has_userinfo","ip_host","explicit_port","punycode")
TOKEN = re.compile(r"(?u)\b\w\w+\b")
MAX_BYTES = 24 * 1024 * 1024

def sigmoid(x):
    return 1 / (1 + math.exp(-max(-40, min(40, x))))

def f32(x):
    return struct.unpack("f", struct.pack("f", x))[0]

def canonical(model):
    return json.dumps(model, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def model_id(model):
    return hashlib.sha256(canonical(model)).hexdigest()[:20]

def number(x):
    return type(x) in (int,float) and math.isfinite(x) and abs(x) <= 1e9

def validate(model, kind):
    if not isinstance(model,dict) or model.get("schema") != 1 or model.get("kind") != kind or model.get("fixture") is not False:
        raise ValueError("Invalid or fixture artifact")
    if not re.fullmatch(r"[0-9a-f]{64}",model.get("dataset_sha256","")):
        raise ValueError("Missing dataset provenance")
    if kind == "sms":
        vocab, idf, weights = (model[k] for k in ("vocab","idf","weights"))
        n = len(vocab)
        if not 0 < n <= 30000 or len(idf)!=n or len(weights)!=n or not all(type(i)==int for i in vocab.values()) or set(vocab.values())!=set(range(n)):
            raise ValueError("Invalid vocabulary")
        if not all(isinstance(k,str) and 1<=len(k)<=20000 for k in vocab):
            raise ValueError("Invalid terms")
        if not all(number(v) and v>0 for v in idf) or not all(number(v) for v in weights):
            raise ValueError("Invalid weights")
        if not number(model["bias"]) or model["algorithm"] not in ("nb","logistic","svm"):
            raise ValueError("Invalid linear model")
    elif kind == "url":
        if model.get("features")!=list(FEATURES):
            raise ValueError("Feature schema mismatch")
        if model["algorithm"]=="logistic":
            if len(model["weights"])!=len(FEATURES) or not all(number(x) for x in model["weights"]) or not number(model["bias"]):
                raise ValueError("Invalid linear model")
        elif model["algorithm"]=="forest":
            trees=model["trees"]
            if not 1<=len(trees)<=100:
                raise ValueError("Invalid tree count")
            for tree in trees:
                if not 1<=len(tree)<=2047:
                    raise ValueError("Invalid tree size")
                for i,node in enumerate(tree):
                    feature,threshold,left,right,prob=node
                    if not number(threshold) or not number(prob) or not 0<=prob<=1:
                        raise ValueError("Invalid tree value")
                    if feature==-2:
                        if left!=-1 or right!=-1:raise ValueError("Invalid leaf")
                    elif not (type(feature)==int and 0<=feature<len(FEATURES) and type(left)==int and type(right)==int and i<left<len(tree) and i<right<len(tree)):
                        raise ValueError("Invalid tree edges")
        else:raise ValueError("Unsupported algorithm")
    else:raise ValueError("Unsupported task")
    return model

def load(path,kind):
    path=Path(path)
    if path.stat().st_size>MAX_BYTES:raise ValueError("Model file exceeds limit")
    return validate(json.loads(path.read_text(encoding="utf-8")),kind)

def sms_vector(model,text):
    words=TOKEN.findall(text)
    counts=Counter(words)
    counts.update(a+" "+b for a,b in zip(words,words[1:]))
    values={model["vocab"][term]:count*model["idf"][model["vocab"][term]]
            for term,count in counts.items() if term in model["vocab"]}
    norm=math.sqrt(sum(v*v for v in values.values()))
    return {i:v/norm for i,v in values.items()} if norm else {}

def probability(model,value):
    """Input already redacted for SMS, feature dict for URL."""
    if model["kind"]=="sms":
        x=sms_vector(model,value)
        if not x:return None
        return sigmoid(model["bias"]+sum(model["weights"][i]*v for i,v in x.items()))
    x=[value[k] for k in FEATURES]
    if model["algorithm"]=="logistic":
        return sigmoid(model["bias"]+sum(w*v for w,v in zip(model["weights"],x)))
    x=list(map(f32,x))
    scores=[]
    for tree in model["trees"]:
        i=0
        while True:
            feature,threshold,left,right,prob=tree[i]
            if feature==-2:
                scores.append(prob);break
            i=left if x[feature]<=threshold else right
    return sum(scores)/len(scores)

def assess(model,content,identifier=None):
    kind=model["kind"]
    value=redact_text(content) if kind=="sms" else url_features(content)[0]
    p=probability(model,value)
    method=kind+"-ml-"+(identifier or model_id(model))
    if p is None:
        return {"score":0,"level":"INCONCLUSIVE","method":method,
                "evidence":["No known model vocabulary; no assessment possible."]}
    score=round(100*p)
    labels=("SPAM_SIGNALS","LIMITED_SPAM_SIGNALS") if kind=="sms" else ("PHISHING_SIGNALS","LIMITED_PHISHING_SIGNALS")
    evidence=["Selected "+model["algorithm"]+" classifier; score is uncalibrated, not a fraud probability."]
    if kind=="sms":
        evidence.append("SMS spam is not equivalent to fraud; classification uses redacted word and phrase patterns.")
        # Do not expose learned vocabulary or original user text in persisted evidence.
        evidence.append("Known model terms matched: "+str(len(sms_vector(model,value))))
    else:
        evidence.append("Lexical URL features only; destination was not visited or verified.")
        if value["has_userinfo"]:evidence.append("URL contains user information.")
        if value["ip_host"]:evidence.append("URL host is an IP address.")
    return {"score":score,"level":labels[0] if score>=50 else labels[1],"method":method,"evidence":evidence}
