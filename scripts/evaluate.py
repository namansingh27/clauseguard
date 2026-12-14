"""Compare engines on CUAD test contracts.

    python scripts/evaluate.py --engines baseline
    python scripts/evaluate.py --engines baseline legalbert llm_zero_shot llm_few_shot cascade --llm_contracts 10

LLM engines cost money, so they run on a random sample of test contracts
(--llm_contracts). Every engine is also scored on that same sample so the
comparison is fair.

Outputs (reports/):
    summary.csv              one row per engine and contract set
    per_clause_<engine>.csv  precision / recall / F1 / F2 per clause type
    comparison.md            tables ready to paste into the report
    recall_by_clause.png     chart for the report
"""
import argparse
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from sklearn.metrics import fbeta_score, precision_recall_fscore_support

from clauseguard.config import PROCESSED_DIR, REPORTS_DIR, clause_by_key, clause_keys
from clauseguard.grounding import verify_quote
from clauseguard.pipeline import get_engine


def score(y_true: np.ndarray, y_pred: np.ndarray, keys: list[str]) -> pd.DataFrame:
    rows = []
    for j, k in enumerate(keys):
        p, r, f, _ = precision_recall_fscore_support(y_true[:, j], y_pred[:, j], average="binary", zero_division=0)
        rows.append({"clause": k, "support": int(y_true[:, j].sum()), "precision": p, "recall": r, "f1": f,
                     "f2": fbeta_score(y_true[:, j], y_pred[:, j], beta=2, zero_division=0)})
    return pd.DataFrame(rows)


ENGINE_ORDER = ["baseline", "legalbert", "llm_zero_shot", "llm_few_shot", "cascade"]
SET_ORDER = ["full_test", "llm_sample"]


def _order(S: pd.DataFrame) -> pd.DataFrame:
    rank_e = {e: i for i, e in enumerate(ENGINE_ORDER)}
    rank_s = {s: i for i, s in enumerate(SET_ORDER)}
    return (S.assign(_e=S.engine.map(lambda e: rank_e.get(e, len(rank_e))),
                     _s=S.set.map(lambda s: rank_s.get(s, len(rank_s))))
            .sort_values(["_e", "engine", "_s", "set"]).drop(columns=["_e", "_s"]).reset_index(drop=True))


def merge_summary(new: pd.DataFrame, path: Path) -> pd.DataFrame:
    """Rows from this run replace earlier rows with the same (engine, set); all other rows are kept."""
    if path.exists():
        old = pd.read_csv(path)
        done = set(zip(new.engine, new.set))
        old = old[[(e, s) not in done for e, s in zip(old.engine, old.set)]]
        new = pd.concat([old, new], ignore_index=True)
    return _order(new)


def load_per_clause(S: pd.DataFrame) -> dict:
    """All per_clause_<engine>_<set>.csv files, in summary order, then any others."""
    found = {}
    for f in REPORTS_DIR.glob("per_clause_*.csv"):
        stem = f.stem[len("per_clause_"):]
        for s in SET_ORDER:
            if stem.endswith("_" + s):
                found[(stem[:-len(s) - 1], s)] = pd.read_csv(f)
    ordered = [k for k in zip(S.engine, S.set) if k in found]
    return {k: found[k] for k in ordered + sorted(set(found) - set(ordered))}


def write_reports(S: pd.DataFrame, keys: list) -> None:
    """Write comparison.md and recall_by_clause.png from the merged summary and all per_clause_*.csv files."""
    per_clause = load_per_clause(S)
    labels = clause_by_key()
    lines = ["# Evaluation results", "",
             "Paragraph level metrics on CUAD test contracts (contracts never seen in training).",
             "Contract level = did the engine find the clause anywhere in the contract.", "",
             S.round(3).to_markdown(index=False), ""]
    for (e, s), m in per_clause.items():
        lines += [f"## {e} ({s})", "", m.assign(clause=m.clause.map(lambda k: labels[k]["label"]))
                  .round(3).to_markdown(index=False), ""]
    (REPORTS_DIR / "comparison.md").write_text("\n".join(lines))

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        target_set = "llm_sample" if (S.set == "llm_sample").any() else "full_test"
        items = [(e, m) for (e, s), m in per_clause.items() if s == target_set]
        fig, ax = plt.subplots(figsize=(10, 5.5))
        w = 0.8 / max(len(items), 1)
        x = np.arange(len(keys))
        for i, (e, m) in enumerate(items):
            m = m.set_index("clause").reindex(keys)
            ax.barh(x + i * w, m.recall, height=w, label=e)
        ax.set_yticks(x + w * (len(items) - 1) / 2, [labels[k]["label"] for k in keys])
        ax.set_xlabel("Recall (share of lawyer-marked clauses found)")
        ax.set_xlim(0, 1)
        ax.invert_yaxis()
        ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=max(len(items), 1), frameon=False)
        ax.set_title(f"Recall by clause type ({target_set.replace('_', ' ')})", loc="left", pad=24)
        ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout()
        fig.savefig(REPORTS_DIR / "recall_by_clause.png", dpi=150)
    except Exception as ex:
        print("chart skipped:", ex)


def run_engine(name, df, keys, api_key=None):
    eng = get_engine(name, api_key=api_key)
    t0 = time.time()
    Y = np.zeros((len(df), len(keys)), dtype=int)
    n_quotes = n_verified = 0
    for c, g in df.groupby("contract", sort=False):
        preds = eng.classify(g.text.tolist())
        for (i, text), pr in zip(zip(g.index, g.text), preds):
            row = df.index.get_loc(i)
            for k in pr.labels:
                n_quotes += 1
                ok = verify_quote(pr.quotes.get(k) or text, text)[0]
                n_verified += ok
                if ok:  # unverified findings are dropped, exactly as in the app
                    Y[row, keys.index(k)] = 1
    secs = time.time() - t0
    usage = getattr(eng, "usage", None)
    return Y, {"seconds": secs, "quotes": n_quotes, "verified": n_verified,
               "cost_usd": usage.cost_usd if usage else 0.0, "llm_calls": usage.calls if usage else 0,
               "routed_share": getattr(eng, "routed_share", None)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engines", nargs="+", default=["baseline"])
    ap.add_argument("--llm_contracts", type=int, default=10)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()

    keys = clause_keys()
    df = pd.read_csv(PROCESSED_DIR / "paragraphs.csv")
    test = df[df.split == "test"]
    contracts = sorted(test.contract.unique())
    sample = sorted(random.Random(a.seed).sample(contracts, min(a.llm_contracts, len(contracts))))
    uses_llm = any(e.startswith("llm") or e == "cascade" for e in a.engines)

    sets = {"full_test": test}
    if uses_llm:
        sets["llm_sample"] = test[test.contract.isin(sample)]

    REPORTS_DIR.mkdir(exist_ok=True)
    summary = []
    for e in a.engines:
        for set_name, d in sets.items():
            if set_name == "full_test" and (e.startswith("llm") or e == "cascade"):
                continue
            print(f"Running {e} on {set_name} ({d.contract.nunique()} contracts, {len(d)} paragraphs)...")
            Y, info = run_engine(e, d, keys)
            T = d[keys].values
            m = score(T, Y, keys)
            # contract level: did we detect the clause anywhere in the contract?
            dc = pd.DataFrame(Y, columns=keys, index=d.index).groupby(d.contract).max()
            tc = d.groupby("contract")[keys].max()
            mc = score(tc.values, dc.loc[tc.index].values, keys)
            n_c = d.contract.nunique()
            summary.append({
                "engine": e, "set": set_name, "contracts": n_c,
                "macro_precision": m.precision.mean(), "macro_recall": m.recall.mean(),
                "macro_f1": m.f1.mean(), "macro_f2": m.f2.mean(),
                "contract_level_recall": mc.recall.mean(), "contract_level_precision": mc.precision.mean(),
                "grounded_share": info["verified"] / info["quotes"] if info["quotes"] else 1.0,
                "unverified_dropped": info["quotes"] - info["verified"],
                "sec_per_contract": info["seconds"] / n_c,
                "cost_per_contract_usd": info["cost_usd"] / n_c,
                "routed_to_llm": info["routed_share"]})
            m.insert(0, "engine", e)
            m.to_csv(REPORTS_DIR / f"per_clause_{e}_{set_name}.csv", index=False)

    S = merge_summary(pd.DataFrame(summary), REPORTS_DIR / "summary.csv")
    S.to_csv(REPORTS_DIR / "summary.csv", index=False)
    print("\n", S.round(3).to_string(index=False))

    write_reports(S, keys)
    print("Wrote", REPORTS_DIR)


if __name__ == "__main__":
    main()
