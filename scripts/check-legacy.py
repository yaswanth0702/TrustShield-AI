import json
from smoke import base_url, wait_ready, request, require

def main():
    base = base_url()
    wait_ready(base)
    scan_id = "11111111-2222-4333-8444-555555555555"
    status, body = request(base, "/api/scans/" + scan_id)
    require(status == 200, "Legacy scan missing after upgrade")
    scan = json.loads(body)
    require(scan["id"] == scan_id and scan["score"] == 70 and scan["level"] == "HIGH"
            and scan["type"] == "TEXT" and scan["method"] == "heuristic-v1"
            and scan["evidence"] == ["Gift-card payment language","Urgent language","Upfront-fee language"],
            "Legacy scan changed during upgrade")
    print("PASS: Phase 3 scan ID, score, method and ordered evidence preserved")

if __name__ == "__main__":
    main()
