"""End-to-end checks against a running container, using only Python's standard library."""

import json
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"


def post(path, payload):
    req = Request(
        url + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=8) as response:
        return json.load(response)


with urlopen(url + "/health", timeout=8) as health:
    assert json.load(health) == {"status": "ok"}
with urlopen(url, timeout=8) as page:
    assert "DocTriage" in page.read().decode()
text = "فاتورة ضريبية\nرقم الفاتورة: QA-1\nالمورد: دار الورق\nالتاريخ: 2026-09-16\nالمجموع الفرعي: ٨٠٠\nالضريبة: ٤٠\nالإجمالي: ٨٦٠"
r = post("/triage", {"text": text})
assert r["expected"] == "840.00" and not r["can_approve"]
try:
    post("/review", {"run_id": r["run_id"], "action": "approve"})
except HTTPError as err:
    assert err.code == 409
else:
    raise AssertionError("Incorrect invoice approved")
fixed = post("/triage", {"text": text.replace("٨٦٠", "٨٤٠")})
assert fixed["status"] == "ready"
assert (
    post("/review", {"run_id": fixed["run_id"], "action": "approve"})["status"]
    == "approved"
)
print("PASS: health, UI, Arabic mismatch blocked, corrected amount approved.")
