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

def test_sms_missing_model(monkeypatch, tmp_path):
    monkeypatch.setenv("SMS_TRAINED_PATH",str(tmp_path/"absent-trained.json"))
    monkeypatch.setenv("SMS_MODEL_PATH", str(tmp_path / "absent.json"))
    assert client.post("/analyze", json={"type":"SMS","content":"claim prize"}).status_code == 503

def test_sms_model(monkeypatch, tmp_path):
    monkeypatch.setenv("SMS_TRAINED_PATH",str(tmp_path/"absent-trained.json"))
    import json
    from sms_model import train
    model = train([("spam","claim prize"),("spam","claim prize"),("ham","meet lunch"),("ham","meet lunch")])
    path = tmp_path / "sms.json"
    path.write_text(json.dumps(model))
    monkeypatch.setenv("SMS_MODEL_PATH", str(path))
    result = client.post("/analyze", json={"type":"SMS","content":"claim prize"})
    assert result.status_code == 200
    assert result.json()["method"] == "sms-nb-v1"
    assert result.json()["score"] > 50
    assert client.post("/analyze", json={"type":"SMS","content":"unknown"}).json()["level"] == "INCONCLUSIVE"

def test_phase7_lookalike_and_template():
    assert analyze("URL","https://paypa1.com")["score"] == 25
    assert analyze("URL","https://paypal.com")["score"] == 0
    result = analyze("TEXT","Your account has been suspended confirm your identity immediately to restore access")
    assert result["score"] == 15 and result["method"] == "heuristic-v2"

def test_phase7_exact_reference(monkeypatch):
    from threat_index import ThreatIndex
    import app as module
    index = ThreatIndex([{"domain":"risk.example","source":"synthetic fixture"}])
    monkeypatch.setattr(module,"THREATS",index)
    assert analyze("URL","https://risk.example")["score"] == 25
    assert analyze("URL","https://unknown.example")["score"] == 0

def test_unicode_hostname_and_control_characters():
    assert analyze("URL","https://straße.example")["score"] == 20
    assert client.post("/analyze",json={"type":"URL","content":"https://bad..example"}).status_code == 422
    assert client.post("/analyze",json={"type":"URL","content":"https://example.com/\u0000"}).status_code == 422

def test_trained_url_unavailable(monkeypatch,tmp_path):
    monkeypatch.setenv("URL_TRAINED_PATH",str(tmp_path/"absent.json"))
    assert client.post("/analyze",json={"type":"URL_ML","content":"https://example.invalid"}).status_code==503

def test_trained_url_runtime(monkeypatch):
    import app as module
    from ml_pipeline.runtime import FEATURES, model_id
    # In-memory fixture only; never activate or report as a trained model.
    fixture={"kind":"url","algorithm":"logistic","weights":[0]*len(FEATURES),"bias":1}
    monkeypatch.setattr(module,"trained",lambda path,kind:(fixture,model_id(fixture)))
    result=client.post("/analyze",json={"type":"URL_ML","content":"https://example.invalid"})
    assert result.status_code==200
    assert result.json()["level"]=="PHISHING_SIGNALS"
    assert result.json()["method"].startswith("url-ml-")
    assert client.post("/analyze",json={"type":"URL_ML","content":"file:///example"}).status_code==422
