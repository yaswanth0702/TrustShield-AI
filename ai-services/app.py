from urllib.parse import urlsplit
import re
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Literal

app = FastAPI(title="TrustShield detector")
class Request(BaseModel):
    type: Literal["TEXT", "URL"]
    content: str = Field(min_length=1, max_length=20000)

RULES = {
    "gift card": (25, "Gift-card payment language"),
    "wire transfer": (20, "Wire-transfer language"),
    "verification code": (20, "Verification-code request language"),
    "act now": (15, "Urgent language"),
    "upfront fee": (30, "Upfront-fee language"),
    "password": (10, "Password-related language"),
}

def analyze(kind, content):
    evidence = []
    score = 0
    if not content.strip():
        raise ValueError("Content must not be blank")
    if kind == "TEXT":
        normalized = content.casefold()
        for phrase, (weight, reason) in RULES.items():
            if re.search(r"\b" + re.escape(phrase) + r"\b", normalized):
                score += weight
                evidence.append(reason)
    else:
        if len(content) > 2048 or any(c.isspace() for c in content):
            raise ValueError("Invalid URL")
        try:
            parsed = urlsplit(content)
            host = parsed.hostname
            _ = parsed.port
        except ValueError:
            raise ValueError("Invalid URL")
        if parsed.scheme not in ("http", "https") or not host:
            raise ValueError("Enter an HTTP or HTTPS URL")
        # Analyze only the string; never fetch the destination.
        if parsed.scheme == "http":
            score += 15
            evidence.append("Unencrypted HTTP scheme")
        if parsed.username is not None:
            score += 35
            evidence.append("URL includes user information")
        if "xn--" in host or any(ord(c) > 127 for c in host):
            score += 20
            evidence.append("Internationalized hostname; verify spelling")
        if len(host.split(".")) > 5:
            score += 15
            evidence.append("Many hostname labels")
    score = min(score, 100)
    return {"score": score, "level": "HIGH" if score >= 60 else "REVIEW" if score >= 25 else "LIMITED_SIGNALS",
            "evidence": evidence, "method": "heuristic-v1"}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/analyze")
def run_scan(request: Request):
    try:
        return analyze(request.type, request.content)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
