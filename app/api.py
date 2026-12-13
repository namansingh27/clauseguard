"""ClauseGuard backend: REST API + the review workspace UI.

Run from the project root:
    uvicorn app.api:app --reload
Then open http://localhost:8000          (review workspace)
API docs at http://localhost:8000/docs
"""
import re
import sys
import uuid
from pathlib import Path
from typing import Dict, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from clauseguard import feedback as fb
from clauseguard.config import SAMPLES_DIR, load_clauses, load_playbook
from clauseguard.llm_client import LLMClient
from clauseguard.memo import build_docx, build_markdown
from clauseguard.pipeline import ENGINES, available_engines, get_engine, review_contract
from clauseguard.qa import ask
from clauseguard.segment import load_document

app = FastAPI(title="ClauseGuard API", version="2.0",
              description="AI first-pass contract review: clause detection, playbook risk scoring, grounded quotes.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])

REVIEWS: Dict[str, dict] = {}   # in-memory store for this demo server
FRONTEND = ROOT / "frontend" / "dist"


# ------------------------------------------------------------------ helpers
def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _locate(quote: str, para: str) -> Tuple[int, int]:
    """Character span of the quote inside the paragraph text (whole paragraph if not exact)."""
    q = _norm(quote)
    i = para.find(q)
    if i >= 0 and q:
        return i, i + len(q)
    i = para.lower().find(q.lower()[:60]) if len(q) > 20 else -1
    if i >= 0:
        return i, min(len(para), i + len(q))
    return 0, len(para)


def _annotate(r: dict) -> dict:
    for f in r["findings"]:
        for ev in ([f["evidence"]] if f.get("evidence") else []) + f.get("other_evidence", []):
            ev["q_start"], ev["q_end"] = _locate(ev["quote"], ev["paragraph"])
    return r


def _playbook(min_cap_months: Optional[int], preferred_law: Optional[str]) -> dict:
    pb = load_playbook()
    if min_cap_months:
        pb["rules"]["cap_on_liability"]["amber_if_months_below"] = int(min_cap_months)
    if preferred_law:
        pb["preferred_governing_law"] = [s.strip() for s in preferred_law.split(",") if s.strip()]
    return pb


# ------------------------------------------------------------------ API for the workspace UI
@app.get("/api/config")
def config(x_api_key: Optional[str] = Header(None), x_provider: str = Header("anthropic")):
    pb = load_playbook()
    return {
        "engines": [{"id": e, "label": ENGINES[e]} for e in available_engines(x_api_key, x_provider)],
        "llm_available": LLMClient.available(x_provider, x_api_key),
        "clauses": [{"key": c["key"], "label": c["label"], "why": c["why_it_matters"]} for c in load_clauses()],
        "playbook": {"name": pb["name"], "preferred_governing_law": pb["preferred_governing_law"],
                     "min_cap_months": pb["rules"]["cap_on_liability"]["amber_if_months_below"]},
        "samples": [{"name": p.name, "kind": p.suffix[1:].upper(), "size_kb": round(p.stat().st_size / 1024)}
                    for p in sorted(SAMPLES_DIR.glob("*.pdf")) + sorted(SAMPLES_DIR.glob("*.txt"))],
    }


@app.post("/api/review")
async def api_review(file: Optional[UploadFile] = File(None), sample: Optional[str] = Form(None),
                     engine: str = Form("baseline"), llm_extract: bool = Form(False),
                     min_cap_months: Optional[int] = Form(None), preferred_law: Optional[str] = Form(None),
                     x_api_key: Optional[str] = Header(None), x_provider: str = Header("anthropic")):
    if file is not None:
        doc = load_document(file.filename, await file.read())
    elif sample:
        p = (SAMPLES_DIR / Path(sample).name)
        if not p.exists():
            raise HTTPException(404, f"Sample '{sample}' not found")
        doc = load_document(p.name, p.read_bytes())
    else:
        raise HTTPException(400, "Upload a file or choose a sample contract.")
    if engine not in available_engines(x_api_key, x_provider):
        raise HTTPException(400, f"The '{engine}' engine needs an API key or a trained model. Available: {available_engines(x_api_key, x_provider)}")
    if not doc.text.strip():
        raise HTTPException(422, "No text could be read from this file. Scanned PDFs need OCR first.")
    try:
        eng = get_engine(engine, api_key=x_api_key, provider=x_provider)
        client = LLMClient(x_provider, api_key=x_api_key) if llm_extract and LLMClient.available(x_provider, x_api_key) else None
        r = review_contract(doc, eng, _playbook(min_cap_months, preferred_law), extractor_client=client)
    except Exception as e:
        raise HTTPException(500, f"Review failed: {e}")
    rid = uuid.uuid4().hex[:12]
    r["id"] = rid
    REVIEWS[rid] = _annotate(r)
    return r


class MemoBody(BaseModel):
    review_id: str
    decisions: dict = {}
    reviewer: str = ""
    fmt: str = "docx"


@app.post("/api/memo")
def api_memo(body: MemoBody):
    r = REVIEWS.get(body.review_id) or _missing()
    stem = Path(r["contract"]).stem[:60]
    if body.fmt == "md":
        return Response(build_markdown(r, body.reviewer, body.decisions), media_type="text/markdown",
                        headers={"Content-Disposition": f'attachment; filename="Review memo {stem}.md"'})
    return Response(build_docx(r, body.reviewer, body.decisions),
                    media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="Review memo {stem}.docx"'})


@app.post("/api/memo/preview")
def api_memo_preview(body: MemoBody):
    r = REVIEWS.get(body.review_id) or _missing()
    return {"markdown": build_markdown(r, body.reviewer, body.decisions)}


class AskBody(BaseModel):
    review_id: str
    question: str


@app.post("/api/ask")
def api_ask(body: AskBody, x_api_key: Optional[str] = Header(None), x_provider: str = Header("anthropic")):
    r = REVIEWS.get(body.review_id) or _missing()
    client = LLMClient(x_provider, api_key=x_api_key) if LLMClient.available(x_provider, x_api_key) else None
    return ask(body.question, r["paragraphs"], client)


class FeedbackBody(BaseModel):
    review_id: str
    decisions: dict
    reviewer: str = ""


@app.post("/api/feedback")
def api_feedback(body: FeedbackBody):
    r = REVIEWS.get(body.review_id) or _missing()
    return {"saved": fb.save(r, body.decisions, body.reviewer)}


def _missing():
    raise HTTPException(404, "Review not found. The server may have restarted; run the review again.")


# ------------------------------------------------------------------ simple integration endpoints
@app.get("/health")
def health():
    return {"status": "ok", "engines": {e: ENGINES[e] for e in available_engines()}}


@app.post("/review")
async def review(file: UploadFile = File(...), engine: str = Form("baseline"), include_text: bool = Form(False)):
    if engine not in available_engines():
        raise HTTPException(400, f"Engine '{engine}' not available. Options: {available_engines()}")
    r = review_contract(load_document(file.filename, await file.read()), get_engine(engine))
    if not include_text:
        r.pop("paragraphs")
    return r


# ------------------------------------------------------------------ serve the built UI
if FRONTEND.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = FRONTEND / path
        return FileResponse(f if path and f.is_file() else FRONTEND / "index.html")
