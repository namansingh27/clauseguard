"""Cascade engine: cheap model first, LLM only where the cheap model is unsure.

The local model (baseline or Legal-BERT) scores every paragraph. Routing is per
clause k, using the local model's own tuned threshold t_k:
* confident positive: score >= max(0.9, t_k)          -> label kept, no LLM
* uncertain:          0.5 * t_k <= score < max(0.9, t_k) -> paragraph goes to the
                      LLM, which decides that label
* confident negative: score < 0.5 * t_k               -> no label

Fixed cutoffs ignored the fact that tuned thresholds differ a lot between clause
types (0.125 to 0.9 for Legal-BERT). `low` / `high` still override the per-clause
cutoffs for every clause when given.

This keeps most of the LLM's accuracy at a fraction of its cost, a common
production pattern called model routing.
"""
from __future__ import annotations

from typing import Dict, Optional, Tuple

from . import Prediction

SURE_MIN = 0.9      # a confident positive needs at least this score
UNSURE_FACTOR = 0.5  # below this fraction of t_k is a confident negative


class CascadeEngine:
    def __init__(self, local, llm, low: Optional[float] = None, high: Optional[float] = None,
                 keep_local_positives: bool = False):
        """keep_local_positives: when the LLM rejects an uncertain label whose local
        score is at or above t_k (so the local model alone would have kept it), keep it
        anyway. Favours recall over precision. Off by default."""
        self.local, self.llm, self.low, self.high = local, llm, low, high
        self.keep_local_positives = keep_local_positives
        self.thresholds: Dict[str, float] = dict(getattr(local, "thresholds", {}) or {})
        self.name = f"cascade_{local.name}+{llm.name}"
        self.n_seen = self.n_routed = 0  # across all classify() calls (one per contract)

    @property
    def routed_share(self) -> float:
        """Share of all paragraphs seen so far that were sent to the LLM."""
        return self.n_routed / max(self.n_seen, 1)

    @property
    def usage(self):
        return self.llm.usage

    def cutoffs(self, key: str) -> Tuple[float, float]:
        """(low, high) for one clause: below low is a confident negative, at or above high
        a confident positive, in between goes to the LLM."""
        t = self.thresholds.get(key, 0.5)
        low = self.low if self.low is not None else UNSURE_FACTOR * t
        high = self.high if self.high is not None else max(SURE_MIN, t)
        return low, high

    def _local_quote(self, text: str, lp: Prediction, key: str) -> str:
        return lp.quotes.get(key) or (
            self.local.best_sentence(text, key) if hasattr(self.local, "best_sentence") else text[:400])

    def classify(self, texts: list[str]) -> list[Prediction]:
        local_preds = self.local.classify(texts)
        final: list[Prediction] = []
        unsure: Dict[int, list] = {}
        for i, lp in enumerate(local_preds):
            p = Prediction(source=self.local.name)
            for k, s in lp.scores.items():
                low, high = self.cutoffs(k)
                if s >= high:
                    p.labels.add(k)
                    p.scores[k] = s
                    p.quotes[k] = self._local_quote(texts[i], lp, k)
                elif s >= low:
                    unsure.setdefault(i, []).append(k)
            final.append(p)

        routed = sorted(unsure)
        self.n_seen += len(texts)
        self.n_routed += len(routed)
        if routed:
            llm_preds = self.llm.classify([texts[i] for i in routed])
            for i, lpd in zip(routed, llm_preds):
                p, lp = final[i], local_preds[i]
                p.source = f"{self.local.name}+{self.llm.name}"
                for k in unsure[i]:  # the LLM decides only the uncertain labels
                    if k in lpd.labels:
                        p.labels.add(k)
                        p.scores[k] = max(lp.scores.get(k, 0.0), 0.95)
                        p.quotes[k] = lpd.quotes.get(k, "")
                    elif self.keep_local_positives and k in lp.labels:
                        p.labels.add(k)
                        p.scores[k] = lp.scores[k]
                        p.quotes[k] = self._local_quote(texts[i], lp, k)
        return final
