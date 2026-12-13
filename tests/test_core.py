"""Core tests. Run: python -m pytest -q
The LLM tests use a fake client, so no API key or network is needed."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from clauseguard.config import load_playbook
from clauseguard.extract import extract_rules
from clauseguard.grounding import verify_quote
from clauseguard.playbook import assess
from clauseguard.segment import Document, split_paragraphs

PARA = ("12. Limitation of Liability. In no event shall either party's aggregate liability exceed the fees paid "
        "by Customer in the three (3) months preceding the claim. This limitation shall not apply to breaches of "
        "confidentiality.")


def test_grounding_accepts_real_and_rejects_fake():
    assert verify_quote("aggregate liability exceed the fees paid by Customer", PARA)[0]
    assert verify_quote("aggregate  liability exceed\nthe fees paid by Customer", PARA)[0]  # whitespace ok
    assert not verify_quote("liability is capped at twelve months of fees", PARA)[0]


def test_extract_and_assess_cap():
    f = extract_rules("cap_on_liability", PARA)
    assert f["cap_months"] == 3
    assert assess("cap_on_liability", f, load_playbook())["level"] == "amber"
    f = extract_rules("cap_on_liability", "liability shall not exceed the fees paid in the one (1) month prior")
    assert assess("cap_on_liability", f, load_playbook())["level"] == "red"


def test_notice_and_governing_law():
    pb = load_playbook()
    f = extract_rules("notice_to_terminate_renewal", "unless either party gives ninety (90) days written notice")
    assert f["notice_days"] == 90 and assess("notice_to_terminate_renewal", f, pb)["level"] == "red"
    f = extract_rules("governing_law", "governed by the laws of the State of New Jersey")
    assert assess("governing_law", f, pb)["level"] == "green"
    f = extract_rules("governing_law", "governed by the laws of the State of Texas")
    assert assess("governing_law", f, pb)["level"] == "amber"


def test_renewal_detection():
    f = extract_rules("renewal_term", "This Agreement shall automatically renew for successive one (1) year periods.")
    assert f["auto_renewal"] and f["renewal_period_days"] == 365


def test_segment_offsets():
    text = "Title\n\n" + PARA + "\n\n" + "Short.\n\n" + PARA.replace("12.", "13.")
    paras = split_paragraphs(Document("t", text))
    for p in paras:
        assert p.text.split()[0] in " ".join(text[p.start:p.end].split())


class FakeClient:
    """Returns one real quote and one hallucinated quote."""
    def __init__(self):
        from clauseguard.llm_client import Usage
        self.usage = Usage()

    def complete_json(self, system, user, max_tokens=0):
        self.usage.calls += 1
        return {"results": [{"id": 0, "clauses": [
            {"type": "cap_on_liability", "quote": "aggregate liability exceed the fees paid by Customer in the three (3) months"},
            {"type": "non_compete", "quote": "Customer shall not compete anywhere in the world for ten years."}]}]}


def test_llm_engine_and_grounding_drop():
    from clauseguard.engines.llm import LLMEngine
    from clauseguard.pipeline import review_contract
    eng = LLMEngine.__new__(LLMEngine)
    eng.mode, eng.batch_size, eng.name, eng.retriever = "zero_shot", 6, "llm_zero_shot", None
    eng.client, eng.keys, eng.system = FakeClient(), ["cap_on_liability", "non_compete"], ""
    r = review_contract(Document("t", PARA), eng)
    present = {f["key"] for f in r["findings"] if f["present"]}
    assert "cap_on_liability" in present
    assert "non_compete" not in present            # hallucinated quote was dropped
    assert len(r["dropped_unverified"]) == 1
