"""LLM engine: prompt based clause classification with Claude (or a local
Ollama model).

Modes
* zero_shot: clause definitions only
* few_shot:  definitions + similar labeled examples retrieved from the training set

The model must return, for each clause it finds, a quote copied word for word
from the paragraph. The grounding module later checks every quote against the
source text and drops anything that does not match.
"""
from __future__ import annotations

import json

from ..config import load_clauses
from ..llm_client import LLMClient
from . import Prediction

SYSTEM = """You are a meticulous contract review assistant working for a law firm.
You read contract paragraphs and identify which of the following clause types each paragraph contains.

Clause types:
{defs}

Rules:
1. A paragraph can contain zero, one or several clause types.
2. Only label a clause type if the paragraph itself contains that clause. Do not guess.
3. For every clause type you label, copy the single most relevant sentence from the paragraph WORD FOR WORD as the quote. Never paraphrase.
4. Reply with JSON only, no other text, in exactly this shape:
{{"results": [{{"id": <paragraph id>, "clauses": [{{"type": "<clause key>", "quote": "<verbatim sentence>"}}]}}]}}
Include every paragraph id, using an empty "clauses" list when none apply."""


def _defs() -> str:
    return "\n".join(f"- {c['key']}: {c['description']}" for c in load_clauses())


class LLMEngine:
    def __init__(self, mode: str = "few_shot", provider: str = "anthropic", model: str | None = None,
                 api_key: str | None = None, batch_size: int = 6, retriever=None):
        self.mode, self.batch_size = mode, batch_size
        self.name = f"llm_{mode}"
        self.client = LLMClient(provider, model, api_key)
        self.keys = [c["key"] for c in load_clauses()]
        self.system = SYSTEM.format(defs=_defs())
        self.retriever = None
        if mode == "few_shot":
            if retriever is None:
                from .retriever import ExampleRetriever
                retriever = ExampleRetriever()
            self.retriever = retriever

    @property
    def usage(self):
        return self.client.usage

    def _prompt(self, batch: list[str]) -> str:
        parts = []
        if self.retriever is not None:
            ex = self.retriever.examples_for(batch)
            lines = ["Here are labeled examples from other contracts, reviewed by lawyers:"]
            for e in ex:
                lines.append(f"EXAMPLE: {e['text']}\nLABELS: {', '.join(e['labels']) or 'none'}\n")
            parts.append("\n".join(lines))
        body = "\n\n".join(f"[id={i}] {t}" for i, t in enumerate(batch))
        parts.append(f"Now label these paragraphs:\n\n{body}")
        return "\n\n".join(parts)

    def classify(self, texts: list[str]) -> list[Prediction]:
        out: list[Prediction] = []
        for s in range(0, len(texts), self.batch_size):
            batch = texts[s:s + self.batch_size]
            preds = [Prediction(source=self.name) for _ in batch]
            try:
                data = self.client.complete_json(self.system, self._prompt(batch), max_tokens=1500)
                results = data.get("results", data) if isinstance(data, dict) else data
                for r in results:
                    i = int(r.get("id", -1))
                    if not 0 <= i < len(batch):
                        continue
                    for c in r.get("clauses", []):
                        k = c.get("type")
                        if k in self.keys:
                            preds[i].labels.add(k)
                            preds[i].scores[k] = 1.0
                            preds[i].quotes[k] = c.get("quote", "")
            except (json.JSONDecodeError, KeyError, TypeError, ValueError) as e:
                for p in preds:
                    p.source += f" (parse error: {type(e).__name__})"
            out.extend(preds)
        return out
