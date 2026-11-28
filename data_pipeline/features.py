"""Inference-compatible, deterministic lexical features; never open a submitted URL."""
import ipaddress
import re
import unicodedata
from urllib.parse import urlsplit

URL_RE=re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>]+")
EMAIL_RE=re.compile(r"(?i)\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b")
PHONE_RE=re.compile(r"(?<!\w)\+?\d(?:[\d .()\-]{5,}\d)(?!\w)")

def normalize_text(value):
    text=unicodedata.normalize("NFKC",value).casefold()
    return " ".join(text.split())

def redact_text(value):
    text=normalize_text(value)
    text=URL_RE.sub(" <url> ",text)
    text=EMAIL_RE.sub(" <email> ",text)
    text=PHONE_RE.sub(" <number> ",text)
    return " ".join(text.split())

def text_features(text):
    return {"chars":len(text),"words":len(text.split()),"url_tokens":text.count("<url>"),
            "email_tokens":text.count("<email>"),"number_tokens":text.count("<number>")}

def url_features(value):
    if not value or len(value)>2048 or any(c.isspace() or ord(c)<32 or ord(c)==127 for c in value):
        raise ValueError("Invalid URL")
    try:
        p=urlsplit(value)
        host=p.hostname
        port=p.port
    except ValueError as exc:
        raise ValueError("Invalid URL") from exc
    if p.scheme not in ("http","https") or not host:
        raise ValueError("Invalid URL")
    host=host.removesuffix(".").lower()
    try:
        ip=ipaddress.ip_address(host)
        host=ip.compressed
        is_ip=1
    except ValueError:
        try:host=host.encode("idna").decode("ascii")
        except UnicodeError as exc:raise ValueError("Invalid host") from exc
        if len(host)>253 or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",x) for x in host.split(".")):
            raise ValueError("Invalid host")
        is_ip=0
    # Only lexical data available at inference; no page, DNS, dataset score or target-derived fields.
    f={"url_length":len(value),"host_length":len(host),"host_labels":len(host.split(".")),
       "path_length":len(p.path),"query_length":len(p.query),"digit_count":sum(c.isdigit() for c in value),
       "hyphens":host.count("-"),"at_count":value.count("@"),"percent_count":value.count("%"),
       "https":int(p.scheme=="https"),"has_userinfo":int(p.username is not None),
       "ip_host":is_ip,"explicit_port":int(port is not None),"punycode":int("xn--" in host)}
    # Coarse grouping intentionally keeps all subdomains under the final two labels together.
    # It is not a Public Suffix List and can overgroup e.g. co.uk.
    group=host if is_ip else ".".join(host.split(".")[-2:])
    return f,group
