"""Review one contract from the command line.

    python scripts/review.py "sample_contracts/DEMO Acme Cloud MSA.pdf"
    python scripts/review.py contract.pdf --engine cascade --out memo.docx
"""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from clauseguard.memo import build_docx, build_markdown
from clauseguard.pipeline import get_engine, review_contract
from clauseguard.segment import load_document

ICON = {"red": "[RED]  ", "amber": "[AMBER]", "green": "[GREEN]"}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--engine", default="baseline",
                    choices=["baseline", "legalbert", "llm_zero_shot", "llm_few_shot", "cascade"])
    ap.add_argument("--out", help="write memo to .md or .docx")
    a = ap.parse_args()
    p = Path(a.file)
    r = review_contract(load_document(p.name, p.read_bytes()), get_engine(a.engine))
    print(f"\n{r['contract']}\nOverall risk: {r['overall_risk']}  {r['counts']}  ({r['seconds']}s, ${r['llm_cost_usd']})\n")
    for f in r["findings"]:
        print(f"{ICON[f['level']]} {f['label']}: {f['message']}")
        if f.get("evidence"):
            print(f"          \"{f['evidence']['quote'][:160]}\"")
    if r["dropped_unverified"]:
        print(f"\nGrounding check rejected {len(r['dropped_unverified'])} unverified finding(s).")
    if a.out:
        data = build_docx(r) if a.out.endswith(".docx") else build_markdown(r).encode()
        Path(a.out).write_bytes(data)
        print("\nMemo written to", a.out)
