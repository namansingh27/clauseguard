"""Regression tests for offline 'Ask the contract' retrieval (no LLM, no network)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest

from clauseguard.qa import ask
from clauseguard.segment import load_document, split_paragraphs

DEMO = ROOT / "sample_contracts" / "DEMO Acme Cloud MSA.pdf"
NOT_ADDRESSED = "Not addressed in this contract."


@pytest.fixture(scope="module")
def paragraphs():
    doc = load_document(DEMO.name, DEMO.read_bytes())
    return [{"idx": p.idx, "page": p.page, "start": p.start, "end": p.end, "text": p.text}
            for p in split_paragraphs(doc)]


@pytest.mark.parametrize("question, section", [
    ("What happens if the company is acquired?", "9."),
    ("Can the vendor end the contract early?", "4."),
    ("Which state's law applies?", "10."),
    ("How much can we get back if they mess up?", "7."),
])
def test_plain_english_question_finds_right_section(paragraphs, question, section):
    r = ask(question, paragraphs)
    assert r["passages"], f"no passages for {question!r}"
    assert r["passages"][0]["text"].startswith(section), r["passages"][0]["text"][:80]


@pytest.mark.parametrize("question", [
    "What happens if the company is acquired?",
    "Can the vendor end the contract early?",
    "Is there a clause about unicorns on Mars?",
    "zzqx blorf vrumple",
    "the and of",
])
def test_no_llm_never_claims_not_addressed(paragraphs, question):
    assert ask(question, paragraphs, client=None)["answer"] != NOT_ADDRESSED
