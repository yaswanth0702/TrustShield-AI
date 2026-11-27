import pytest
from fastapi.testclient import TestClient
from app import app, analyze

client = TestClient(app)

def test_text_evidence():
    result = analyze("TEXT", "Act now and pay an upfront fee using a gift card.")
    assert result["level"] == "HIGH"
    assert len(result["evidence"]) == 3

def test_low_signals_not_safe():
    assert analyze("TEXT", "Hello")["level"] == "LIMITED_SIGNALS"

@pytest.mark.parametrize("url", ["file:///etc/passwd", "https://", "https://a b.example", "https://a.example:bad"])
def test_invalid_urls(url):
    assert client.post("/analyze", json={"type": "URL", "content": url}).status_code == 422

def test_url_no_network():
    result = analyze("URL", "http://user@xn--test.example")
    assert result["score"] == 70

def test_blank():
    assert client.post("/analyze", json={"type": "TEXT", "content": "  "}).status_code == 422

def test_oversize():
    assert client.post("/analyze", json={"type": "TEXT", "content": "x"*20001}).status_code == 422
