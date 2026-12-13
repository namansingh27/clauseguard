"""Download CUAD (if needed) and build data/processed/paragraphs.csv + contracts.csv."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from clauseguard.config import clause_keys
from clauseguard.data_prep import build_dataset

if __name__ == "__main__":
    df = build_dataset()
    print(df.groupby("split").agg(contracts=("contract", "nunique"), paragraphs=("text", "size")))
    print("\nParagraphs per clause type:\n", df[clause_keys()].sum().to_string())
