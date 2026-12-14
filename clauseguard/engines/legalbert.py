"""Deep learning engine: Legal-BERT fine-tuned for multi label clause
classification. Train it on a free Colab GPU with notebooks/finetune_legalbert_colab.ipynb
(or scripts/train_legalbert.py), then copy the output folder to models/legalbert/.
"""
from __future__ import annotations

import json
import time
from functools import lru_cache

import numpy as np

from ..config import MODELS_DIR
from ..segment import split_sentences
from . import Prediction

MODEL_DIR = MODELS_DIR / "legalbert"


@lru_cache(maxsize=1)
def _deps_importable() -> bool:
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
    except Exception:  # ImportError, or a broken install that fails on import
        return False
    return True


class LegalBertEngine:
    name = "legalbert"

    def __init__(self, model_dir=MODEL_DIR, device: str | None = None, max_len: int = 384):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        if not (model_dir / "config.json").exists():
            raise FileNotFoundError("Legal-BERT model not found in models/legalbert. Train it in Colab first.")
        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tok = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_dir).to(self.device).eval()
        meta = json.loads((model_dir / "clauseguard_meta.json").read_text())
        self.keys, self.thresholds, self.max_len = meta["keys"], meta["thresholds"], max_len

    @classmethod
    def is_available(cls) -> bool:
        """True only if the model files exist AND torch + transformers import."""
        return (MODEL_DIR / "config.json").exists() and _deps_importable()

    def predict_proba(self, texts: list[str], bs: int = 16) -> np.ndarray:
        outs = []
        with self.torch.no_grad():
            for i in range(0, len(texts), bs):
                enc = self.tok(texts[i:i + bs], truncation=True, max_length=self.max_len,
                               padding=True, return_tensors="pt").to(self.device)
                outs.append(self.torch.sigmoid(self.model(**enc).logits).cpu().numpy())
        return np.vstack(outs) if outs else np.zeros((0, len(self.keys)))

    def classify(self, texts: list[str]) -> list[Prediction]:
        t0 = time.time()
        P = self.predict_proba(texts)
        out = []
        for i, text in enumerate(texts):
            pred = Prediction(source=self.name)
            hits = []
            for j, k in enumerate(self.keys):
                pred.scores[k] = float(P[i, j])
                if P[i, j] >= self.thresholds[k]:
                    pred.labels.add(k)
                    hits.append((j, k))
            if hits:
                sents = split_sentences(text)
                SP = self.predict_proba(sents)
                for j, k in hits:
                    pred.quotes[k] = sents[int(np.argmax(SP[:, j]))]
            out.append(pred)
        self.last_latency = time.time() - t0
        return out
