"""Paths, settings and config loading."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"
SAMPLES_DIR = ROOT / "sample_contracts"
FEEDBACK_DB = DATA_DIR / "feedback.duckdb"

# Load .env if python-dotenv is available (optional)
try:  # pragma: no cover
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except Exception:
    pass

ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
# low suits classification and extraction; raise to medium/high if accuracy needs it
ANTHROPIC_EFFORT = os.getenv("ANTHROPIC_EFFORT", "low")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")

# Price per million tokens (USD). Update to current pricing before reporting costs.
PRICE_INPUT_PER_M = float(os.getenv("PRICE_INPUT_PER_M", "2.0"))
PRICE_OUTPUT_PER_M = float(os.getenv("PRICE_OUTPUT_PER_M", "10.0"))


@lru_cache
def load_clauses() -> list[dict]:
    with open(CONFIG_DIR / "clauses.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)["clauses"]


def clause_keys() -> list[str]:
    return [c["key"] for c in load_clauses()]


def clause_by_key() -> dict[str, dict]:
    return {c["key"]: c for c in load_clauses()}


def cuad_to_key() -> dict[str, str]:
    return {c["cuad_name"].lower(): c["key"] for c in load_clauses()}


def load_playbook(path: str | Path | None = None) -> dict:
    with open(path or CONFIG_DIR / "playbook.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)
