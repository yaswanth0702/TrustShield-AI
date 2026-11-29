from urllib.parse import urlsplit
import json
import os
from functools import lru_cache
from pathlib import Path
from algorithms import PhraseMatcher
from threat_index import ThreatIndex, canonical_host, lookalike
from similarity import resembles_template
from sms_model import classify
from ml_pipeline.runtime import load as load_trained, assess as assess_trained, model_id
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Literal

app = FastAPI(title="TrustShield detector")
class Request(BaseModel):
    type: Literal["TEXT", "URL", "SMS", "URL_ML"]
    content: str = Field(min_length=1, max_length=20000)

RULES = {
    "gift card": (25, "Gift-card payment language"),
    "wire transfer": (20, "Wire-transfer language"),
    "verification code": (20, "Verification-code request language"),
    "act now": (15, "Urgent language"),
    "upfront fee": (30, "Upfront-fee language"),
    "password": (10, "Password-related language"),
}

MATCHER = PhraseMatcher(RULES)
THREATS = ThreatIndex.load(os.environ.get('THREAT_SNAPSHOT_PATH', '/models/threat-domains.json'))

@lru_cache(maxsize=1)
def load_sms_model(path):
    model = json.loads(Path(path).read_text(encoding="utf-8"))
    if model.get("version") != "sms-nb-v1" or not isinstance(model.get("weights"), dict):
        raise ValueError("Invalid model artifact")
    return model

@lru_cache(maxsize=2)
def trained(path,kind):
    model=load_trained(path,kind)
    return model,model_id(model)

def analyze(kind, content):
    evidence = []
    score = 0
    if not content.strip():
        raise ValueError("Content must not be blank")
    if kind in ("SMS","URL_ML"):
        task="sms" if kind=="SMS" else "url"
        path=os.environ.get(task.upper()+"_TRAINED_PATH","/models/"+task+"-trained.json")
        if Path(path).exists() or kind=="URL_ML":
            try:
                model,identifier=trained(path,task)
            except (OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError):
                raise HTTPException(503,"Trained model not available")
            return assess_trained(model,content,identifier)
    if kind == "SMS":
        try:
            model = load_sms_model(os.environ.get("SMS_MODEL_PATH", "/models/sms.json"))
        except (OSError, ValueError):
            raise HTTPException(503, "SMS model not available")
        result = classify(model, content)
        if result is None:
            return {"score": 0, "level": "INCONCLUSIVE",
                    "evidence": ["No known model vocabulary; no assessment possible."],
                    "method": "sms-nb-v1"}
        return result
    if kind == "TEXT":
        matches = MATCHER.find(content)
        for phrase, (weight, reason) in RULES.items():
            if phrase in matches:
                score += weight
                evidence.append(reason)
        if resembles_template(content):
            score += 15
            evidence.append('Similarity to an illustrative scam message template; verify context')
    else:
        if len(content) > 2048 or any(c.isspace() or ord(c)<32 or ord(c)==127 for c in content):
            raise ValueError("Invalid URL")
        try:
            parsed = urlsplit(content)
            host = parsed.hostname
            _ = parsed.port
        except ValueError:
            raise ValueError("Invalid URL")
        if parsed.scheme not in ("http", "https") or not host:
            raise ValueError("Enter an HTTP or HTTPS URL")
        original_host = host
        host = canonical_host(host)
        # Analyze only the string; never fetch the destination.
        if parsed.scheme == "http":
            score += 15
            evidence.append("Unencrypted HTTP scheme")
        if parsed.username is not None:
            score += 35
            evidence.append("URL includes user information")
        if "xn--" in host or any(ord(c) > 127 for c in original_host):
            score += 20
            evidence.append("Internationalized hostname; verify spelling")
        if len(host.split(".")) > 5:
            score += 15
            evidence.append("Many hostname labels")
        if lookalike(host):
            score += 25
            evidence.append("Hostname spelling resembles a protected reference domain; verify independently")
        if THREATS.lookup(host) is not None:
            score += 25
            evidence.append("Exact match in local reference snapshot; confirm provenance and freshness")
    score = min(score, 100)
    return {"score": score, "level": "HIGH" if score >= 60 else "REVIEW" if score >= 25 else "LIMITED_SIGNALS",
            "evidence": evidence, "method": "heuristic-v2"}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/analyze")
def run_scan(request: Request):
    try:
        return analyze(request.type, request.content)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
