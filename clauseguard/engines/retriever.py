"""Finds labeled training paragraphs similar to a new paragraph, to use as
few-shot examples in the LLM prompt ("dynamic few-shot").

Default: TF-IDF cosine similarity (free, offline).
Optional: Voyage AI voyage-law-2 embeddings, a model trained for legal text
(set VOYAGE_API_KEY and use backend="voyage").
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from ..config import MODELS_DIR, PROCESSED_DIR, clause_keys


class ExampleRetriever:
    def __init__(self, backend: str = "tfidf", n_negatives: int = 1500, seed: int = 0):
        df = pd.read_csv(PROCESSED_DIR / "paragraphs.csv")
        tr = df[df.split == "train"]
        keys = clause_keys()
        pos = tr[tr[keys].sum(axis=1) > 0]
        neg = tr[tr[keys].sum(axis=1) == 0]
        neg = neg[neg.text.str.len() > 150].sample(min(n_negatives, len(neg)), random_state=seed)
        self.pool = pd.concat([pos, neg]).reset_index(drop=True)
        self.pool = self.pool[self.pool.text.str.len() <= 1200].reset_index(drop=True)
        self.keys, self.backend = keys, backend
        if backend == "voyage":
            self._init_voyage()
        else:
            self.vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
            self.M = self.vec.fit_transform(self.pool.text)

    # ---------------------------------------------------------------- voyage
    def _init_voyage(self):
        import voyageai

        self.vo = voyageai.Client(api_key=os.getenv("VOYAGE_API_KEY"))
        cache = MODELS_DIR / "voyage_pool.npy"
        if cache.exists() and len(np.load(cache)) == len(self.pool):
            self.E = np.load(cache)
        else:
            embs = []
            texts = self.pool.text.tolist()
            for i in range(0, len(texts), 64):
                embs += self.vo.embed(texts[i:i + 64], model="voyage-law-2", input_type="document").embeddings
            self.E = np.array(embs, dtype=np.float32)
            np.save(cache, self.E)
        self.E /= np.linalg.norm(self.E, axis=1, keepdims=True)

    def _sims(self, texts: list[str]) -> np.ndarray:
        if self.backend == "voyage":
            q = np.array(self.vo.embed(texts, model="voyage-law-2", input_type="query").embeddings, dtype=np.float32)
            q /= np.linalg.norm(q, axis=1, keepdims=True)
            return q @ self.E.T
        return (self.vec.transform(texts) @ self.M.T).toarray()

    # ---------------------------------------------------------------- public
    def examples_for(self, texts: list[str], per_text: int = 2, max_total: int = 10) -> list[dict]:
        """Top similar labeled paragraphs for a batch, de-duplicated."""
        S = self._sims(texts)
        chosen: list[int] = []
        for row in S:
            for j in np.argsort(-row)[:per_text]:
                if j not in chosen:
                    chosen.append(int(j))
        out = []
        for j in chosen[:max_total]:
            r = self.pool.iloc[j]
            out.append({"text": r.text, "labels": [k for k in self.keys if r[k] == 1]})
        return out
