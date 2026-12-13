"""Baseline engine: TF-IDF features + one logistic regression per clause type.

Runs fully offline on a laptop CPU in about a minute. It is the yardstick the
deep learning and LLM engines must beat, and the first stage of the cascade.
Per clause thresholds are tuned on the validation set to maximise F2 (recall
weighted twice as much as precision), because a missed clause costs a client
far more than a false alarm costs a lawyer.

The trained model is saved as plain arrays, not a pickle, so it loads on any
scikit-learn version:
  models/baseline_tfidf.npz   W [n_clauses, n_features], b [n_clauses], idf [n_features]
  models/baseline_tfidf.json  keys, thresholds, vocabulary (token -> column index)
Inference rebuilds the TF-IDF transform (PortableTfidf) and computes
sigmoid(X @ W.T + b) with numpy.
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
import sklearn
from scipy import sparse
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import fbeta_score

from ..config import MODELS_DIR, PROCESSED_DIR, clause_keys
from ..segment import split_sentences
from . import Prediction

MODEL_PATH = MODELS_DIR / "baseline_tfidf.npz"
META_PATH = MODELS_DIR / "baseline_tfidf.json"


class PortableTfidf:
    """Rebuilds a fitted TfidfVectorizer(sublinear_tf=True, norm="l2") from its
    vocabulary and idf weights, without pickling any scikit-learn object."""

    def __init__(self, vocabulary: dict[str, int], idf: np.ndarray):
        self.vocabulary = vocabulary
        self.idf = np.asarray(idf, dtype=np.float64)
        self.counter = CountVectorizer(vocabulary=vocabulary, ngram_range=(1, 2),
                                       strip_accents="unicode")

    def transform(self, texts: list[str]) -> sparse.csr_matrix:
        X = self.counter.transform(texts).astype(np.float64).tocsr()
        X.data = 1.0 + np.log(X.data)                      # sublinear tf (all stored counts are >= 1)
        X = X @ sparse.diags(self.idf)                     # multiply by idf
        X = sparse.csr_matrix(X)
        norms = np.sqrt(np.asarray(X.multiply(X).sum(axis=1)).ravel())
        norms[norms == 0] = 1.0
        return sparse.diags(1.0 / norms) @ X               # L2-normalise each row


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 0.5 * (1.0 + np.tanh(0.5 * z))                  # numerically stable logistic


class BaselineEngine:
    name = "baseline"

    def __init__(self, vec=None, W=None, b=None, thresholds=None, keys=None):
        self.vec = vec
        self.W = W            # [n_clauses, n_features], rows in self.keys order
        self.b = b            # [n_clauses]
        self.thresholds = thresholds or {}
        self.keys = keys or clause_keys()
        self._row = {k: i for i, k in enumerate(self.keys)}

    # ------------------------------------------------------------ training
    @classmethod
    def train(cls, df: pd.DataFrame | None = None, beta: float = 2.0) -> "BaselineEngine":
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression

        df = df if df is not None else pd.read_csv(PROCESSED_DIR / "paragraphs.csv")
        tr, va = df[df.split == "train"], df[df.split == "val"]
        keys = clause_keys()
        vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_df=0.9, sublinear_tf=True,
                              max_features=150_000, strip_accents="unicode")
        Xtr, Xva = vec.fit_transform(tr.text), vec.transform(va.text)
        coefs, intercepts, thresholds = [], [], {}
        for k in keys:
            m = LogisticRegression(C=4.0, class_weight="balanced", max_iter=2000)
            m.fit(Xtr, tr[k])
            p = m.predict_proba(Xva)[:, 1]
            grid = np.linspace(0.05, 0.95, 37)
            scores = [fbeta_score(va[k], p >= t, beta=beta, zero_division=0) for t in grid]
            thresholds[k] = float(grid[int(np.argmax(scores))])
            coefs.append(m.coef_.ravel())
            intercepts.append(float(m.intercept_[0]))
        W, b = np.vstack(coefs), np.asarray(intercepts)
        vocab = {t: int(i) for t, i in vec.vocabulary_.items()}

        MODELS_DIR.mkdir(exist_ok=True)
        np.savez_compressed(MODEL_PATH, W=W, b=b, idf=vec.idf_)
        META_PATH.write_text(json.dumps({"keys": keys, "thresholds": thresholds,
                                         "trained_with_sklearn": sklearn.__version__,
                                         "vocabulary": vocab}), encoding="utf-8")
        return cls(PortableTfidf(vocab, vec.idf_), W, b, thresholds, keys)

    @classmethod
    def load(cls) -> "BaselineEngine":
        """Load the saved arrays. Works on any scikit-learn version. If no saved model
        exists but data/processed/paragraphs.csv does, trains one (about 15 seconds)."""
        if MODEL_PATH.exists() and META_PATH.exists():
            with np.load(MODEL_PATH) as z:
                W, b, idf = z["W"], z["b"], z["idf"]
            meta = json.loads(META_PATH.read_text(encoding="utf-8"))
            return cls(PortableTfidf(meta["vocabulary"], idf), W, b, meta["thresholds"], meta["keys"])
        if (PROCESSED_DIR / "paragraphs.csv").exists():
            print("Baseline model not found; training it now (one time, ~15s)...")
            return cls.train()
        raise FileNotFoundError("Baseline model not found. Unzip ClauseGuard_data.zip into the project, "
                                "or run: python scripts/build_dataset.py && python scripts/train_baseline.py")

    # ------------------------------------------------------------ inference
    def predict_proba(self, texts: list[str]) -> np.ndarray:
        X = self.vec.transform(texts)
        return _sigmoid(np.asarray(X @ self.W.T) + self.b)

    def best_sentence(self, text: str, key: str) -> str:
        """Evidence quote: the sentence in the paragraph that scores highest for this clause."""
        sents = split_sentences(text)
        if len(sents) == 1:
            return sents[0]
        j = self._row[key]
        z = np.asarray(self.vec.transform(sents) @ self.W[j]).ravel() + self.b[j]
        return sents[int(np.argmax(z))]

    def classify(self, texts: list[str]) -> list[Prediction]:
        t0 = time.time()
        P = self.predict_proba(texts)
        out = []
        for i, text in enumerate(texts):
            pred = Prediction(source=self.name)
            for j, k in enumerate(self.keys):
                pred.scores[k] = float(P[i, j])
                if P[i, j] >= self.thresholds[k]:
                    pred.labels.add(k)
                    pred.quotes[k] = self.best_sentence(text, k)
            out.append(pred)
        self.last_latency = time.time() - t0
        return out
