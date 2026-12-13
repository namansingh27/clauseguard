"""API tests for the review workspace backend (no network, baseline engine)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app.api import app

c = TestClient(app)


def test_config_lists_samples_and_baseline():
    d = c.get("/api/config").json()
    assert any(e["id"] == "baseline" for e in d["engines"])
    assert any(s["name"].endswith(".pdf") for s in d["samples"])


def test_review_memo_ask_flow():
    r = c.post("/api/review", data={"sample": "DEMO Acme Cloud MSA.pdf", "engine": "baseline"}).json()
    assert r["overall_risk"] == "High" and r["counts"]["red"] >= 1
    f = next(x for x in r["findings"] if x["present"] and x["level"] == "red")
    ev = f["evidence"]
    assert ev["paragraph"][ev["q_start"]:ev["q_end"]].strip()   # highlight span points at real text

    kept = c.post("/api/memo/preview", json={"review_id": r["id"], "decisions": {}}).json()["markdown"]
    dropped = c.post("/api/memo/preview", json={"review_id": r["id"],
                                               "decisions": {f["key"]: {"decision": "reject"}}}).json()["markdown"]
    assert f["label"] in kept and f["label"] not in dropped        # rejected findings leave the memo

    docx = c.post("/api/memo", json={"review_id": r["id"], "fmt": "docx"})
    assert docx.content[:2] == b"PK"
    a = c.post("/api/ask", json={"review_id": r["id"], "question": "Can the vendor terminate early?"}).json()
    assert a["passages"]


def test_errors_are_clear():
    assert c.post("/api/review", data={"engine": "baseline"}).status_code == 400
    assert c.post("/api/review", data={"sample": "nope.txt"}).status_code == 404
