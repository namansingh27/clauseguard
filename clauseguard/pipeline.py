"""End to end review: document in, structured review out.

    find clauses -> verify quotes -> extract facts -> apply playbook -> flag missing clauses
"""
from __future__ import annotations

import time
from functools import lru_cache

from .config import clause_by_key, load_playbook
from .extract import extract
from .grounding import verify_quote
from .playbook import LEVEL_ORDER, assess, missing_checks, overall_risk
from .segment import Document, split_paragraphs

ENGINES = {
    "baseline": "Baseline (TF-IDF, offline, free)",
    "legalbert": "Legal-BERT (fine-tuned, local)",
    "llm_zero_shot": "Claude zero-shot",
    "llm_few_shot": "Claude few-shot (retrieved examples)",
    "cascade": "Cascade (local model first, Claude when unsure)",
}


@lru_cache
def _baseline():
    from .engines.baseline import BaselineEngine
    return BaselineEngine.load()


@lru_cache
def _legalbert():
    from .engines.legalbert import LegalBertEngine
    return LegalBertEngine()


@lru_cache
def _retriever():
    from .engines.retriever import ExampleRetriever
    return ExampleRetriever()


def available_engines(api_key: str | None = None, provider: str = "anthropic") -> list[str]:
    from .engines.legalbert import LegalBertEngine
    from .llm_client import LLMClient
    out = ["baseline"]
    if LegalBertEngine.is_available():
        out.append("legalbert")
    if LLMClient.available(provider, api_key):
        out += ["llm_zero_shot", "llm_few_shot", "cascade"]
    return out


def get_engine(name: str, api_key: str | None = None, provider: str = "anthropic", model: str | None = None):
    if name == "baseline":
        return _baseline()
    if name == "legalbert":
        return _legalbert()
    from .engines.llm import LLMEngine
    if name == "llm_zero_shot":
        return LLMEngine("zero_shot", provider, model, api_key)
    if name == "llm_few_shot":
        return LLMEngine("few_shot", provider, model, api_key, retriever=_retriever())
    if name == "cascade":
        from .engines.cascade import CascadeEngine
        from .engines.legalbert import LegalBertEngine
        local = _legalbert() if LegalBertEngine.is_available() else _baseline()
        return CascadeEngine(local, LLMEngine("few_shot", provider, model, api_key, retriever=_retriever()))
    raise ValueError(name)


def review_contract(doc: Document, engine, playbook: dict | None = None, extractor_client=None,
                    max_hits_per_clause: int = 3) -> dict:
    t0 = time.time()
    pb = playbook or load_playbook()
    meta = clause_by_key()
    paras = split_paragraphs(doc)
    preds = engine.classify([p.text for p in paras])

    hits: dict[str, list[dict]] = {}
    dropped = []
    for p, pr in zip(paras, preds):
        for k in pr.labels:
            quote = pr.quotes.get(k) or p.text
            ok, score = verify_quote(quote, p.text)
            rec = {"para_idx": p.idx, "page": p.page, "start": p.start, "end": p.end, "paragraph": p.text,
                   "quote": quote, "confidence": round(pr.scores.get(k, 0), 3), "match_score": score,
                   "source": pr.source}
            if ok:
                hits.setdefault(k, []).append(rec)
            else:
                dropped.append({"clause": k, **rec})

    findings = []
    for k, hs in hits.items():
        hs.sort(key=lambda h: -h["confidence"])
        top = hs[:max_hits_per_clause]
        fields = extract(k, " ".join(h["paragraph"] for h in top), extractor_client)
        risk = assess(k, fields, pb)
        findings.append({"key": k, "label": meta[k]["label"], "why_it_matters": meta[k]["why_it_matters"],
                         **risk, "fields": fields, "evidence": top[0], "other_evidence": top[1:],
                         "verified": True, "present": True})
    for m in missing_checks(set(hits), pb):
        findings.append({"key": m["key"], "label": meta[m["key"]]["label"], "why_it_matters": meta[m["key"]]["why_it_matters"],
                         "level": m["level"], "message": m["message"], "recommendation": m["recommendation"],
                         "fields": {}, "evidence": None, "other_evidence": [], "verified": None, "present": False})
    findings.sort(key=lambda f: (LEVEL_ORDER[f["level"]], not f["present"], f["label"]))

    levels = [f["level"] for f in findings]
    usage = getattr(engine, "usage", None)
    return {
        "contract": doc.name,
        "engine": getattr(engine, "name", "?"),
        "playbook": pb.get("name"),
        "n_paragraphs": len(paras),
        "n_words": len(doc.text.split()),
        "counts": {lv: levels.count(lv) for lv in ("red", "amber", "green")},
        "overall_risk": overall_risk(levels),
        "findings": findings,
        "dropped_unverified": dropped,
        "seconds": round(time.time() - t0, 2),
        "llm_calls": usage.calls if usage else 0,
        "llm_cost_usd": round(usage.cost_usd, 4) if usage else 0.0,
        "routed_share": getattr(engine, "routed_share", None),
        "paragraphs": [{"idx": p.idx, "page": p.page, "start": p.start, "end": p.end, "text": p.text} for p in paras],
    }
