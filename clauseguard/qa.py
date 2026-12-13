"""'Ask this contract': grounded question answering over ONE contract.

Retrieves the most relevant paragraphs, asks the LLM to answer only from them
with a verbatim quote, and verifies the quote. With no LLM available it returns
the most relevant passages so the user can read them directly.
"""
from __future__ import annotations

import re

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from .grounding import verify_quote

SYSTEM = """You answer questions about ONE contract using ONLY the numbered passages given.
Reply with JSON only: {"answer": "<short plain English answer>", "quote": "<sentence copied word for word from a passage>", "passage": <passage number>}
If the passages do not answer the question, reply {"answer": "Not addressed in this contract.", "quote": "", "passage": null}.
Never use outside knowledge and never paraphrase the quote."""


# Plain English phrasings (regex, case insensitive) -> the legal terms contracts use.
LEGAL_TERMS = {
    r"acquir|bought|sold|merg|takeover|owner": "change of control acquisition merger assign",
    r"\bend\b|cancel|exit|get out|quit|walk away": "terminate termination",
    r"renew|roll ?over|extend": "renewal renew term notice",
    r"\blaw\b|state|court|jurisdiction|dispute": "governing law governed",
    r"liab|damage|sue|money back|get back|refund|mess up|go(es)? wrong|cap": "liability limitation exceed",
    r"compet": "compete competing non-compete",
    r"exclusive": "exclusive exclusivity",
    r"transfer|assign": "assign assignment transfer consent",
    r"insur": "insurance coverage",
    r"audit|inspect|books|records": "audit records books",
    r"own|ip\b|intellectual|idea|feedback|invent": "intellectual property assign right title interest",
    r"pay|fee|invoice|price|cost": "fees payment invoice",
}
_LEGAL_RE = [(re.compile(p, re.IGNORECASE), terms) for p, terms in LEGAL_TERMS.items()]

MIN_SCORE = 0.03


def expand(question: str) -> str:
    """Append the legal terms matching the question's plain English wording."""
    extra = [terms for rx, terms in _LEGAL_RE if rx.search(question)]
    return " ".join([question] + extra)


def retrieve(question: str, paragraphs: list[dict], k: int = 5) -> list[dict]:
    """Rank paragraphs by word TF-IDF + character n-gram TF-IDF similarity. The
    character n-grams let word variants match (acquired/acquisition)."""
    texts = [p["text"] for p in paragraphs]
    if not texts:
        return []
    corpus = texts + [question]
    word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(4, 5), sublinear_tf=True)
    sims = np.zeros(len(texts))
    for vec in (word, char):
        try:
            vec.fit(corpus)
        except ValueError:          # empty vocabulary, e.g. only stop words
            continue
        sims += (vec.transform([question]) @ vec.transform(texts).T).toarray()[0]
    return [{**paragraphs[i], "score": float(sims[i])}
            for i in np.argsort(-sims)[:k] if sims[i] > MIN_SCORE]


def ask(question: str, paragraphs: list[dict], client=None) -> dict:
    top = retrieve(expand(question), paragraphs)
    if client is None:
        # Word matching can't tell that a topic is absent, so never claim "Not addressed".
        if top:
            return {"answer": "Claude isn't connected, so here are the passages that best match your question.",
                    "quote": "", "verified": None, "passages": top}
        return {"answer": "No passages matched those words. Try the contract's own terms (for example "
                          "'termination' or 'change of control'), or connect Claude for plain English questions.",
                "quote": "", "verified": None, "passages": []}
    if not top:
        return {"answer": "Not addressed in this contract.", "quote": "", "verified": None, "passages": []}
    body = "\n\n".join(f"[{i}] {p['text']}" for i, p in enumerate(top))
    try:
        d = client.complete_json(SYSTEM, f"Passages:\n{body}\n\nQuestion: {question}", max_tokens=500)
    except Exception as e:
        return {"answer": f"LLM error: {e}", "quote": "", "verified": None, "passages": top}
    quote, idx = d.get("quote", ""), d.get("passage")
    src = top[idx] if isinstance(idx, int) and 0 <= idx < len(top) else None
    verified = verify_quote(quote, src["text"])[0] if (quote and src) else None
    if quote and not verified:
        return {"answer": "The model's answer could not be verified against the contract, so it was withheld.",
                "quote": "", "verified": False, "passages": top}
    return {"answer": d.get("answer", ""), "quote": quote, "verified": verified, "source": src, "passages": top}
