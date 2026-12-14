"""Cascade routing and evaluation-report merging (no network, fake engines)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import pandas as pd

from clauseguard.engines import Prediction
from clauseguard.engines.cascade import CascadeEngine


class FakeLocal:
    name = "fake_local"
    thresholds = {"a": 0.2, "b": 0.6, "c": 0.95}

    def __init__(self, scores):
        self.scores = scores

    def classify(self, texts):
        out = []
        for s in self.scores:
            p = Prediction(source=self.name)
            p.scores = dict(s)
            p.labels = {k for k, v in s.items() if v >= self.thresholds[k]}
            p.quotes = {k: "local quote" for k in p.labels}
            out.append(p)
        return out


class FakeLLM:
    name = "fake_llm"
    usage = None

    def __init__(self, says):
        self.says, self.seen = says, []

    def classify(self, texts):
        self.seen.extend(texts)
        out = []
        for _ in texts:
            p = Prediction(source=self.name)
            p.labels = set(self.says)
            p.quotes = {k: "llm quote" for k in self.says}
            out.append(p)
        return out


def test_cutoffs_follow_each_clause_threshold():
    c = CascadeEngine(FakeLocal([]), FakeLLM([]))
    assert c.cutoffs("a") == (0.1, 0.9)     # max(0.9, 0.2)
    assert c.cutoffs("b") == (0.3, 0.9)
    assert c.cutoffs("c") == (0.475, 0.95)  # threshold above 0.9 raises the bar
    assert CascadeEngine(FakeLocal([]), FakeLLM([]), low=0.25, high=0.8).cutoffs("c") == (0.25, 0.8)


def test_routing_and_llm_decides_only_uncertain_labels():
    scores = [
        {"a": 0.95, "b": 0.0, "c": 0.0},   # confident positive a: kept, not routed
        {"a": 0.05, "b": 0.1, "c": 0.4},   # all confident negatives: not routed
        {"a": 0.15, "b": 0.0, "c": 0.0},   # a uncertain (0.1 <= 0.15 < 0.9): routed
        {"a": 0.0, "b": 0.0, "c": 0.5},    # c uncertain (0.475 <= 0.5 < 0.95): routed
    ]
    llm = FakeLLM(["a", "b"])               # b is a confident negative everywhere: must be ignored
    eng = CascadeEngine(FakeLocal(scores), llm)
    preds = eng.classify(["p0", "p1", "p2", "p3"])
    assert llm.seen == ["p2", "p3"]
    assert eng.routed_share == 0.5
    eng.local = FakeLocal([{"a": 0.0, "b": 0.0, "c": 0.0}] * 4)  # second contract: nothing routed
    eng.classify(["q0", "q1", "q2", "q3"])
    assert eng.routed_share == 2 / 8  # counted over both calls, not just the last one
    assert [p.labels for p in preds] == [{"a"}, set(), {"a"}, set()]
    assert preds[2].quotes["a"] == "llm quote"


def test_keep_local_positives_overrides_llm_rejection():
    scores = [{"a": 0.5, "b": 0.0, "c": 0.0}]  # above t_a=0.2 but below 0.9: uncertain
    assert CascadeEngine(FakeLocal(scores), FakeLLM([])).classify(["p"])[0].labels == set()
    kept = CascadeEngine(FakeLocal(scores), FakeLLM([]), keep_local_positives=True).classify(["p"])[0]
    assert kept.labels == {"a"} and kept.quotes["a"] == "local quote"


def test_merge_summary_replaces_by_engine_and_set(tmp_path):
    from evaluate import merge_summary
    path = tmp_path / "summary.csv"
    pd.DataFrame([{"engine": "cascade", "set": "llm_sample", "macro_f1": 0.1},
                  {"engine": "baseline", "set": "full_test", "macro_f1": 0.5},
                  {"engine": "legalbert", "set": "llm_sample", "macro_f1": 0.8}]).to_csv(path, index=False)
    S = merge_summary(pd.DataFrame([{"engine": "cascade", "set": "llm_sample", "macro_f1": 0.9}]), path)
    assert list(zip(S.engine, S.set, S.macro_f1)) == [
        ("baseline", "full_test", 0.5), ("legalbert", "llm_sample", 0.8), ("cascade", "llm_sample", 0.9)]


def test_legalbert_unavailable_without_torch(monkeypatch):
    import builtins
    from clauseguard.engines import legalbert
    real_import = builtins.__import__

    def no_torch(name, *a, **k):
        if name == "torch":
            raise ImportError("no torch")
        return real_import(name, *a, **k)

    legalbert._deps_importable.cache_clear()
    monkeypatch.setattr(builtins, "__import__", no_torch)
    try:
        assert legalbert.LegalBertEngine.is_available() is False
    finally:
        monkeypatch.undo()
        legalbert._deps_importable.cache_clear()
