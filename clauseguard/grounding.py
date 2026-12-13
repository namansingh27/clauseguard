"""Grounding check: the safeguard against hallucination.

Every quote a model returns must actually appear in the contract. We compare
after normalising whitespace and quote marks; small OCR or spacing differences
are allowed with a fuzzy match. Anything below the bar is rejected and never
shown to the lawyer. (See Mata v. Avianca, 2023, where lawyers were sanctioned
for filing citations an AI made up.)
"""
from __future__ import annotations

import re

from rapidfuzz import fuzz


def _n(s: str) -> str:
    s = s.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", s).strip().lower()


def verify_quote(quote: str, source: str, min_score: float = 92.0, min_len: int = 15) -> tuple[bool, float]:
    """Return (verified, score 0..100)."""
    q, s = _n(quote or ""), _n(source or "")
    if len(q) < min_len:
        return False, 0.0
    if q in s:
        return True, 100.0
    score = fuzz.partial_ratio(q, s)
    return score >= min_score, float(score)
