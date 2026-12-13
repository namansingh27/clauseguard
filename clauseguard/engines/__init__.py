"""Clause classification engines.

Every engine exposes classify(paragraph_texts) -> list[Prediction], where a
Prediction holds, per paragraph, the clause keys found, a score per key, and an
evidence quote per key (the exact sentence the finding is based on).
"""
from dataclasses import dataclass, field


@dataclass
class Prediction:
    labels: set = field(default_factory=set)
    scores: dict = field(default_factory=dict)   # key -> probability / confidence
    quotes: dict = field(default_factory=dict)   # key -> evidence quote
    source: str = ""                             # which engine produced it
