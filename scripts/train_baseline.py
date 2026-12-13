"""Train the offline TF-IDF baseline and save it to models/baseline_tfidf.npz + .json (no pickles)."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from clauseguard.engines.baseline import BaselineEngine, MODEL_PATH

if __name__ == "__main__":
    t = time.time()
    eng = BaselineEngine.train()
    print(f"Trained in {time.time()-t:.0f}s, saved to {MODEL_PATH}")
    for k, v in eng.thresholds.items():
        print(f"  {k:30s} threshold={v:.2f}")
