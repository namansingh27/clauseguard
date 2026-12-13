"""Fine-tune Legal-BERT for multi label clause classification.

Run on a GPU (free Google Colab T4 works: about 25 to 40 minutes for 3 epochs).
    python scripts/train_legalbert.py --epochs 3

Outputs models/legalbert/ (model + tokenizer + clauseguard_meta.json with tuned
thresholds) and reports/legalbert_test_metrics.csv.

Tip: swap --model to "distilbert-base-uncased" or "bert-base-uncased" to test
whether legal pretraining actually helps (a good experiment for the report).
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import fbeta_score, precision_recall_fscore_support
from torch.utils.data import Dataset
from transformers import (AutoModelForSequenceClassification, AutoTokenizer, Trainer,
                          TrainingArguments, set_seed)

from clauseguard.config import MODELS_DIR, PROCESSED_DIR, REPORTS_DIR, clause_keys


class ParaDS(Dataset):
    def __init__(self, df, tok, keys, max_len):
        self.enc = tok(df.text.tolist(), truncation=True, max_length=max_len)
        self.y = df[keys].values.astype(np.float32)

    def __len__(self):
        return len(self.y)

    def __getitem__(self, i):
        item = {k: v[i] for k, v in self.enc.items()}
        item["labels"] = self.y[i]
        return item


class WeightedTrainer(Trainer):
    """BCE loss with positive class weights, because only ~8% of paragraphs hold a key clause."""

    def __init__(self, pos_weight, **kw):
        super().__init__(**kw)
        self.pos_weight = pos_weight

    def compute_loss(self, model, inputs, return_outputs=False, **kw):
        labels = inputs.pop("labels")
        out = model(**inputs)
        loss = torch.nn.functional.binary_cross_entropy_with_logits(
            out.logits, labels, pos_weight=self.pos_weight.to(out.logits.device))
        return (loss, out) if return_outputs else loss


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="nlpaueb/legal-bert-base-uncased")
    ap.add_argument("--epochs", type=float, default=3)
    ap.add_argument("--max_len", type=int, default=384)
    ap.add_argument("--bs", type=int, default=16)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--neg_keep", type=float, default=0.5,
                    help="share of no-clause training paragraphs to keep (speeds up training)")
    ap.add_argument("--out", default=str(MODELS_DIR / "legalbert"))
    ap.add_argument("--limit", type=int, default=0, help="smoke test: cap rows per split")
    a = ap.parse_args()
    set_seed(42)

    keys = clause_keys()
    df = pd.read_csv(PROCESSED_DIR / "paragraphs.csv")
    tr, va, te = (df[df.split == s] for s in ("train", "val", "test"))
    neg = tr[tr[keys].sum(axis=1) == 0].sample(frac=a.neg_keep, random_state=42)
    tr = pd.concat([tr[tr[keys].sum(axis=1) > 0], neg]).sample(frac=1, random_state=42)
    if a.limit:
        tr, va, te = tr.head(a.limit), va.head(a.limit), te.head(a.limit)

    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForSequenceClassification.from_pretrained(
        a.model, num_labels=len(keys), problem_type="multi_label_classification",
        ignore_mismatched_sizes=True)
    pos = tr[keys].values.sum(0)
    pos_weight = torch.tensor(np.clip((len(tr) - pos) / np.maximum(pos, 1), 1, 30) ** 0.5, dtype=torch.float32)

    args = TrainingArguments(
        output_dir="/tmp/legalbert_ckpt", num_train_epochs=a.epochs, learning_rate=a.lr,
        per_device_train_batch_size=a.bs, per_device_eval_batch_size=64, warmup_steps=int(0.06 * a.epochs * len(tr) / a.bs),
        weight_decay=0.01, fp16=torch.cuda.is_available(), logging_steps=100,
        save_strategy="no", report_to=[])
    trainer = WeightedTrainer(pos_weight=pos_weight, model=model, args=args,
                              train_dataset=ParaDS(tr, tok, keys, a.max_len), processing_class=tok)
    trainer.train()

    def probs(d):
        logits = trainer.predict(ParaDS(d, tok, keys, a.max_len)).predictions
        return 1 / (1 + np.exp(-logits))

    # tune one threshold per clause on validation to maximise F2 (recall first)
    Pv = probs(va)
    grid = np.linspace(0.05, 0.95, 37)
    th = {k: float(grid[np.argmax([fbeta_score(va[k], Pv[:, j] >= t, beta=2, zero_division=0) for t in grid])])
          for j, k in enumerate(keys)}

    Pt = probs(te)
    rows = []
    for j, k in enumerate(keys):
        p, r, f, _ = precision_recall_fscore_support(te[k], Pt[:, j] >= th[k], average="binary", zero_division=0)
        rows.append({"clause": k, "precision": p, "recall": r, "f1": f,
                     "f2": fbeta_score(te[k], Pt[:, j] >= th[k], beta=2, zero_division=0)})
    m = pd.DataFrame(rows)
    print(m.round(3).to_string(index=False))
    print("macro F1", m.f1.mean().round(3), "macro recall", m.recall.mean().round(3))

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    trainer.save_model(out)
    tok.save_pretrained(out)
    (out / "clauseguard_meta.json").write_text(json.dumps({"keys": keys, "thresholds": th, "base_model": a.model}, indent=2))
    REPORTS_DIR.mkdir(exist_ok=True)
    m.to_csv(REPORTS_DIR / "legalbert_test_metrics.csv", index=False)
    print("Saved model to", out)


if __name__ == "__main__":
    main()
