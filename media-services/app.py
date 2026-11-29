"""Internal upload service; single bounded parser subprocess, RAM-only temporary files."""
import asyncio
import json
import os
import signal
import sys
import tempfile
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from inspect_media import MAX_BYTES

app = FastAPI(title="TrustShield media inspection", docs_url=None, redoc_url=None, openapi_url=None)
slot = asyncio.Lock()

@app.get("/health")
async def health():
    return {"status": "ok"}

async def collect(request, path):
    size = 0
    with path.open("xb") as out:
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_BYTES:
                raise HTTPException(413, "MEDIA_SIZE_LIMIT")
            out.write(chunk)
    if not size:
        raise HTTPException(400, "EMPTY_MEDIA")

async def parse(path):
    process = await asyncio.create_subprocess_exec(
        sys.executable, "/app/inspect_media.py", str(path), cwd=str(path.parent),
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, start_new_session=True)
    try:
        raw, _ = await asyncio.wait_for(process.communicate(), timeout=25)
        if len(raw) > 32768:
            raise HTTPException(502, "INVALID_MEDIA_RESPONSE")
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeError):
            raise HTTPException(422, "UNREADABLE_MEDIA") from None
        if process.returncode == 2:
            raise HTTPException(422, "UNREADABLE_MEDIA")
        if process.returncode == 3:
            raise HTTPException(503, "MEDIA_TIMEOUT")
        if process.returncode != 0 or not isinstance(result, dict):
            raise HTTPException(502, "INVALID_MEDIA_RESPONSE")
        return result
    except asyncio.TimeoutError:
        raise HTTPException(503, "MEDIA_TIMEOUT") from None
    finally:
        # Kill the whole process group, including native parsers, on cancellation or timeout.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        await process.wait()

@app.post("/inspect")
async def upload(request: Request):
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(415, "UNSUPPORTED_MEDIA")
    if slot.locked():
        raise HTTPException(503, "MEDIA_BUSY")
    async with slot:
        with tempfile.TemporaryDirectory(prefix="media-", dir="/tmp") as folder:
            path = Path(folder) / "input"
            try:
                await asyncio.wait_for(collect(request, path), timeout=10)
            except asyncio.TimeoutError:
                raise HTTPException(408, "UPLOAD_TIMEOUT") from None
            return await parse(path)
