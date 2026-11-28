#!/usr/bin/env python3
"""Local authenticated smoke tests. Adds harmless test accounts and scans."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]

def base_url():
    port = os.environ.get("APP_PORT")
    if port is None:
        env = ROOT / ".env"
        if env.exists():
            for line in env.read_text().splitlines():
                if line.startswith("APP_PORT="):
                    port = line.split("=", 1)[1].strip()
    return "http://127.0.0.1:" + (port or "8080")

def request(base, path, payload=None, token=None, method=None, key=None):
    body = None if payload is None else json.dumps(payload).encode()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if key:
        headers["Idempotency-Key"] = key
    req = Request(base + path, data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=20) as res:
            return res.status, res.read()
    except HTTPError as exc:
        return exc.code, exc.read()

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def wait_ready(base, seconds=180):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            status, body = request(base, "/healthz")
            if status == 200 and json.loads(body).get("status") == "UP":
                return
        except (OSError, URLError, ValueError):
            pass
        time.sleep(2)
    raise RuntimeError("Readiness timed out. Run docker compose ps and docker compose logs.")

def account(base):
    credentials = {"email":str(uuid4())+"@example.invalid","password":"Fixture-"+str(uuid4())}
    status,_ = request(base,"/api/auth/register",credentials)
    require(status==201,"Test registration failed: "+str(status))
    status,body = request(base,"/api/auth/login",credentials)
    require(status==200,"Test login failed: "+str(status))
    return credentials,json.loads(body)

def smoke(base, restart=False):
    wait_ready(base)
    status, body = request(base, "/")
    require(status == 200 and b"TrustShield" in body, "Frontend did not load")
    _, tokens=account(base)
    token=tokens["accessToken"]
    status, body = request(base, "/api/scans", {"type":"TEXT", "content":"Act now and pay an upfront fee using a gift card."},token)
    require(status == 201, "Text submission did not return 201")
    scan = json.loads(body)
    require(scan["score"] == 70 and scan["level"] == "HIGH" and len(scan["evidence"]) == 3,
            "Unexpected heuristic result")
    scan_id = scan["id"]
    status, body = request(base, "/api/scans/" + scan_id,token=token)
    require(status == 200 and json.loads(body)["id"] == scan_id and json.loads(body)["score"] == 70,
            "Database readback failed")
    status, body = request(base, "/api/scans", {"type":"URL", "content":"http://user@xn--test.example"},token)
    require(status == 201 and json.loads(body)["score"] == 70, "URL detector failed")
    for payload in [{"type":"TEXT","content":" "}, {"type":"URL","content":"file:///example"}, {"type":"BAD","content":"example"}]:
        status, _ = request(base, "/api/scans", payload,token)
        require(status == 400, "Invalid input was not rejected: "+str(status))
    status, _ = request(base, "/api/scans/" + str(uuid4()),token=token)
    require(status == 404, "Missing scan did not return 404")
    print("PASS: frontend, login, readiness, text, URL, database readback, validation and missing ID", flush=True)
    if restart:
        subprocess.run(["docker", "compose", "restart", "db", "backend"], cwd=ROOT, check=True)
        wait_ready(base)
        status, body = request(base, "/api/scans/" + scan_id,token=token)
        require(status == 200 and json.loads(body)["score"] == 70,
                "Persisted result or session missing after restart")
        print("PASS: database and session persistence after restart", flush=True)
    request(base,"/api/auth/logout",token=token,method="POST")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default=base_url())
    parser.add_argument("--restart", action="store_true", help="Restart local db and backend")
    args = parser.parse_args()
    url = urlsplit(args.base_url)
    require(url.scheme == "http" and url.hostname in ("127.0.0.1", "localhost")
            and not url.username and not url.password and url.path in ("", "/")
            and not url.query and not url.fragment, "Only local preview URL is allowed")
    smoke(args.base_url.rstrip("/"), args.restart)

if __name__ == "__main__":
    main()
