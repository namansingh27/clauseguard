"""Turn CUAD into a paragraph level, multi label dataset.

Each contract is split into paragraphs. A paragraph gets label 1 for a clause
type if any lawyer marked span for that clause overlaps it. The split is done
by CONTRACT (never by paragraph) so no contract appears in both train and test.
CUAD's official test contracts become our test set; 15% of the remaining
contracts become a validation set used for threshold tuning.
"""
from __future__ import annotations

import io
import json
import random
import urllib.request
import zipfile

import pandas as pd

from .config import PROCESSED_DIR, RAW_DIR, SAMPLES_DIR, clause_keys, cuad_to_key
from .segment import Document, split_paragraphs

# Test set contracts used as demo samples (chosen to show a mix of red, amber and green findings)
DEMO_TITLES = {
    "CENTRACKINTERNATIONALINC_10_29_1999-EX-10.3-WEB SITE HOSTING AGREEMENT",
    "AIRSPANNETWORKSINC_04_11_2000-EX-10.5-Distributor Agreement",
    "PANDIONTHERAPEUTICSHOLDCOLLC_05_22_2020-EX-10.17-CONSULTING AGREEMENT",
    "TEARDROPGOLFCO_10_23_1996-EX-10.12-ENDORSEMENT AGREEMENT",
    "LOOKSMARTLTD_07_20_2012-EX-99.(D)(I)-SPONSORSHIP AGREEMENT",
}

CUAD_ZIP_URL = "https://github.com/TheAtticusProject/cuad/raw/main/data.zip"


def download_cuad() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if (RAW_DIR / "CUADv1.json").exists():
        return
    print(f"Downloading CUAD from {CUAD_ZIP_URL} ...")
    data = urllib.request.urlopen(CUAD_ZIP_URL).read()
    zipfile.ZipFile(io.BytesIO(data)).extractall(RAW_DIR)
    print("Saved to", RAW_DIR)


def build_dataset(val_frac: float = 0.15, seed: int = 42, n_samples: int = 5) -> pd.DataFrame:
    download_cuad()
    data = json.load(open(RAW_DIR / "CUADv1.json", encoding="utf-8"))["data"]
    test_titles = {x["title"] for x in json.load(open(RAW_DIR / "test.json", encoding="utf-8"))["data"]}
    keys = clause_keys()
    name_map = cuad_to_key()

    train_titles = sorted(x["title"] for x in data if x["title"] not in test_titles)
    random.Random(seed).shuffle(train_titles)
    val_titles = set(train_titles[: int(len(train_titles) * val_frac)])

    rows, contracts = [], []
    for x in data:
        title = x["title"]
        ctx = x["paragraphs"][0]["context"]
        split = "test" if title in test_titles else ("val" if title in val_titles else "train")
        spans: dict[str, list[tuple[int, int]]] = {k: [] for k in keys}
        for q in x["paragraphs"][0]["qas"]:
            cat = q["id"].split("__", 1)[1].lower()
            k = name_map.get(cat)
            if k:
                for a in q["answers"]:
                    spans[k].append((a["answer_start"], a["answer_start"] + len(a["text"])))
        paras = split_paragraphs(Document(title, ctx))
        for p in paras:
            r = {"contract": title, "split": split, "para_idx": p.idx, "start": p.start, "end": p.end, "text": p.text}
            for k in keys:
                r[k] = int(any(s < p.end and e > p.start for s, e in spans[k]))
            rows.append(r)
        contracts.append({"contract": title, "split": split, "n_paragraphs": len(paras),
                          **{k: int(bool(spans[k])) for k in keys}})

    df = pd.DataFrame(rows)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(PROCESSED_DIR / "paragraphs.csv", index=False)
    pd.DataFrame(contracts).to_csv(PROCESSED_DIR / "contracts.csv", index=False)

    # copy a few test contracts as demo samples
    SAMPLES_DIR.mkdir(exist_ok=True)
    picked = [x for x in data if x["title"] in DEMO_TITLES] or \
        sorted([x for x in data if x["title"] in test_titles], key=lambda x: len(x["paragraphs"][0]["context"]))[:n_samples]
    for x in picked:
        safe = "".join(c if c.isalnum() or c in " ._" else "_" for c in x["title"])[:90]
        (SAMPLES_DIR / f"{safe}.txt").write_text(x["paragraphs"][0]["context"], encoding="utf-8")
    return df


if __name__ == "__main__":
    d = build_dataset()
    print(d.groupby("split").size())
    print(d[clause_keys()].sum())
