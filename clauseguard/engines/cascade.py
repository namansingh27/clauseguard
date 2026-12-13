"""Cascade engine: cheap model first, LLM only where the cheap model is unsure.

The local model (baseline or Legal-BERT) scores every paragraph.
* Confident positives (score >= high) are kept as they are.
* Paragraphs with no score above `low` are treated as containing no key clause.
* Everything in between is sent to the LLM, which makes the final call.

This keeps most of the LLM's accuracy at a fraction of its cost, a common
production pattern called model routing.
"""
from __future__ import annotations

from . import Prediction


class CascadeEngine:
    def __init__(self, local, llm, low: float = 0.25, high: float = 0.9):
        self.local, self.llm, self.low, self.high = local, llm, low, high
        self.name = f"cascade_{local.name}+{llm.name}"
        self.routed_share = 0.0

    @property
    def usage(self):
        return self.llm.usage

    def classify(self, texts: list[str]) -> list[Prediction]:
        local_preds = self.local.classify(texts)
        routed = []
        final: list[Prediction] = []
        for i, lp in enumerate(local_preds):
            sure = {k for k, s in lp.scores.items() if s >= self.high}
            unsure = any(self.low <= s < self.high for s in lp.scores.values())
            p = Prediction(source=self.local.name)
            for k in sure:
                p.labels.add(k)
                p.scores[k] = lp.scores[k]
                p.quotes[k] = lp.quotes.get(k) or (
                    self.local.best_sentence(texts[i], k) if hasattr(self.local, "best_sentence") else texts[i][:400])
            if unsure:
                routed.append(i)
            final.append(p)
        self.routed_share = len(routed) / max(len(texts), 1)
        if routed:
            llm_preds = self.llm.classify([texts[i] for i in routed])
            for i, lpd in zip(routed, llm_preds):
                p = final[i]
                p.source = f"{self.local.name}+{self.llm.name}"
                for k in lpd.labels:
                    p.labels.add(k)
                    p.scores[k] = max(p.scores.get(k, 0), 0.95)
                    p.quotes[k] = lpd.quotes.get(k, "")
        return final
