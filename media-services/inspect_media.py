"""Bounded file inspection. No raw extracted text or QR payload is returned."""
import json
import math
import os
import re
import resource
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 12_000_000
SIGNALS = {"gift card": "Gift-card payment language", "wire transfer": "Wire-transfer language",
           "verification code": "Verification-code request language", "act now": "Urgent language",
           "upfront fee": "Upfront-fee language", "password": "Password-related language"}

class Invalid(ValueError):
    pass

class Limited(RuntimeError):
    pass


def run(args, timeout=6):
    try:
        with tempfile.TemporaryFile(dir="/tmp") as output:
            p = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=output,
                               stderr=subprocess.DEVNULL, timeout=timeout, check=False)
            if output.tell() > MAX_BYTES:
                raise Limited("PARSER_OUTPUT_LIMIT")
            output.seek(0)
            result = output.read(MAX_BYTES)
    except subprocess.TimeoutExpired as exc:
        raise Limited("PARSER_TIMEOUT") from exc
    if p.returncode != 0:
        raise Invalid("UNREADABLE_MEDIA")
    return result


def file_kind(data):
    if data.startswith(b"%PDF-"):
        return "PDF"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "WAV"
    if data.startswith(b"ID3") or (len(data) >= 2 and data[0] == 255 and data[1] & 0xe0 == 0xe0):
        return "MP3"
    if data[4:8] == b"ftyp":
        return "MP4"
    raise Invalid("UNSUPPORTED_MEDIA")


def text_signals(text, report):
    normalized = " ".join(text[:20000].casefold().split())
    report["textCharacters"] += min(len(text), 20000)
    for phrase, reason in SIGNALS.items():
        if phrase in normalized and reason not in report["evidence"]:
            report["evidence"].append(reason)


def inspect_image(path, report, ocr=True):
    from PIL import Image, ImageOps
    import warnings
    import cv2
    import numpy as np
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(path) as image:
            if image.format not in {"PNG", "JPEG"} or image.width * image.height > MAX_PIXELS or getattr(image, "n_frames", 1) != 1:
                raise Invalid("IMAGE_LIMIT")
            report["width"], report["height"] = image.size
            safe = ImageOps.exif_transpose(image).convert("RGB")
            safe.thumbnail((1800, 1800))
            if ocr:
                cleaned = str(Path(path).parent / "clean.png")
                safe.save(cleaned, format="PNG")
                text = run(["tesseract", cleaned, "stdout", "-l", "eng"], timeout=8).decode("utf-8", "replace")
                text_signals(text, report)
            detector = cv2.QRCodeDetector()
            payload, points, _ = detector.detectAndDecode(np.asarray(safe))
            if points is not None:
                report["qrDetected"] = True
                if payload:
                    report["qrDecoded"] = True
                    try:
                        parsed = urlsplit(payload[:2048])
                        if parsed.scheme in {"http", "https"} and parsed.hostname:
                            report["evidence"].append("QR contains a web link; destination not visited")
                            if parsed.scheme == "http":
                                report["evidence"].append("QR uses unencrypted HTTP")
                            if parsed.username is not None:
                                report["evidence"].append("QR link contains user information")
                        else:
                            report["evidence"].append("QR contains non-web content; not opened")
                    except ValueError:
                        report["evidence"].append("QR content could not be parsed as a web link")


def inspect_pdf(path, report):
    info = run(["pdfinfo", path]).decode("utf-8", "replace")
    pages = re.search(r"^Pages:\s+(\d+)\s*$", info, re.M)
    if not pages or int(pages.group(1)) < 1:
        raise Invalid("UNREADABLE_MEDIA")
    report["pages"] = int(pages.group(1))
    if report["pages"] > 100:
        raise Invalid("PDF_PAGE_LIMIT")
    if re.search(r"^Encrypted:\s+yes", info, re.M):
        raise Invalid("ENCRYPTED_PDF")
    report["pagesSampled"] = min(5, report["pages"])
    text = run(["pdftotext", "-f", "1", "-l", str(report["pagesSampled"]), path, "-"]).decode("utf-8", "replace")
    text_signals(text, report)
    if not text.strip():
        prefix = str(Path(path).parent / "page")
        run(["pdftoppm", "-f", "1", "-l", "1", "-scale-to", "1400", "-png", "-singlefile", path, prefix])
        inspect_image(prefix + ".png", report)
        report["limitations"].append("OCR used only on the first page because no text was extracted from the sampled pages.")
    report["limitations"].append("PDF analysis samples at most five pages; attachments, scripts, signatures and other pages are not verified.")


def inspect_av(path, kind, report):
    fmt = {"WAV": "wav", "MP3": "mp3", "MP4": "mov"}[kind]
    opts = ["-protocol_whitelist", "file,pipe", "-f", fmt]
    if kind == "MP4":
        opts += ["-enable_drefs", "0", "-use_absolute_path", "0"]
    meta = json.loads(run(["ffprobe", "-v", "error", *opts, "-show_entries",
                           "format=duration:stream=codec_type,width,height,sample_rate,channels", "-of", "json", path]))
    streams = meta.get("streams", [])
    if not 1 <= len(streams) <= 8:
        raise Invalid("STREAM_LIMIT")
    duration = float(meta.get("format", {}).get("duration", "nan"))
    if not math.isfinite(duration) or not 0 < duration <= 120:
        raise Invalid("DURATION_LIMIT")
    report["durationSeconds"] = round(duration, 3)
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    video = [s for s in streams if s.get("codec_type") == "video"]
    if kind != "MP4" and (not audio or video):
        raise Invalid("UNREADABLE_MEDIA")
    if not audio and not video:
        raise Invalid("UNREADABLE_MEDIA")
    for s in video:
        w, h = int(s.get("width", 0)), int(s.get("height", 0))
        if not 0 < w * h <= MAX_PIXELS:
            raise Invalid("IMAGE_LIMIT")
    base = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "1", *opts, "-i", path]
    if audio:
        for s in audio:
            if not 1 <= int(s.get("channels", 0)) <= 8 or not 1 <= int(s.get("sample_rate", 0)) <= 192000:
                raise Invalid("STREAM_LIMIT")
        pcm = run([*base, "-map", "0:a:0", "-t", "5", "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:1"])
        samples = [v[0] for v in struct.iter_unpack("<h", pcm)]
        if not samples or len(samples) > 80000:
            raise Invalid("UNREADABLE_MEDIA")
        report["audioSampleSeconds"] = round(len(samples) / 16000, 3)
        report["audioRms"] = round(math.sqrt(sum(v*v for v in samples) / len(samples)) / 32768, 5)
        report["audioClippedFraction"] = round(sum(abs(v) >= 32760 for v in samples) / len(samples), 5)
        report["limitations"].append("Audio statistics cover only the first five seconds; they do not detect synthetic voices.")
    if video:
        frame = str(Path(path).parent / "frame.png")
        run([*base, "-map", "0:v:0", "-frames:v", "1", "-vf", "scale=960:960:force_original_aspect_ratio=decrease", "-threads", "1", frame])
        inspect_image(frame, report)
        report["videoFramesSampled"] = 1
        report["limitations"].append("Only the first video frame is inspected; faces, motion and lip sync are not authenticated.")


def inspect(path, include_auth=True):
    data = Path(path).read_bytes()
    if not 0 < len(data) <= MAX_BYTES:
        raise Invalid("MEDIA_SIZE_LIMIT")
    kind = file_kind(data)
    report = {"format": kind, "method": "media-inspection-v1", "authenticity": "NOT_ASSESSED",
              "textCharacters": 0, "qrDetected": False, "qrDecoded": False, "evidence": [],
              "limitations": ["Inspection is not malware scanning or proof of authenticity. Authenticity assessments, if available, are experimental and separate from inspection findings."]}
    if kind == "PDF":
        inspect_pdf(path, report)
    elif kind in {"PNG", "JPEG"}:
        inspect_image(path, report)
    else:
        inspect_av(path, kind, report)
    report["limitations"].append("OCR is English-only, QR decoding is limited to one code per sampled image, and extracted content may be incomplete.")
    report["evidence"] = list(dict.fromkeys(report["evidence"]))
    report["status"] = "REVIEW" if report["evidence"] else "LIMITED_INSPECTION"
    if include_auth:
        from authenticity import assess
        report["authenticityAssessments"] = assess(path, report)
    return report


if __name__ == "__main__":
    # All parsers run in a separate process, inheriting resource limits.
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", OPENCV_FOR_THREADS_NUM="1")
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_BYTES, MAX_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        print(json.dumps(inspect(sys.argv[1]), allow_nan=False))
    except Invalid as exc:
        print(json.dumps({"error": str(exc)}))
        sys.exit(2)
    except Limited as exc:
        print(json.dumps({"error": str(exc)}))
        sys.exit(3)
    except Exception:
        print(json.dumps({"error": "UNREADABLE_MEDIA"}))
        sys.exit(2)
