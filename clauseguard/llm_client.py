"""One small wrapper for the two LLM backends:
* anthropic: Claude through the Anthropic API (needs ANTHROPIC_API_KEY)
* ollama:    a local open model through Ollama, so client contracts never leave the machine
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass

import requests

from .config import ANTHROPIC_MODEL, OLLAMA_MODEL, OLLAMA_URL, PRICE_INPUT_PER_M, PRICE_OUTPUT_PER_M


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0
    seconds: float = 0.0

    @property
    def cost_usd(self) -> float:
        return self.input_tokens / 1e6 * PRICE_INPUT_PER_M + self.output_tokens / 1e6 * PRICE_OUTPUT_PER_M


class LLMClient:
    def __init__(self, provider: str = "anthropic", model: str | None = None, api_key: str | None = None):
        self.provider = provider
        self.usage = Usage()
        if provider == "anthropic":
            import anthropic

            key = api_key or os.getenv("ANTHROPIC_API_KEY")
            if not key:
                raise RuntimeError("ANTHROPIC_API_KEY is not set. Add it to .env or the app sidebar.")
            self.client = anthropic.Anthropic(api_key=key)
            self.model = model or ANTHROPIC_MODEL
        elif provider == "ollama":
            self.model = model or OLLAMA_MODEL
        else:
            raise ValueError(f"Unknown provider {provider}")

    @staticmethod
    def available(provider: str = "anthropic", api_key: str | None = None) -> bool:
        if provider == "anthropic":
            return bool(api_key or os.getenv("ANTHROPIC_API_KEY"))
        try:
            return requests.get(f"{OLLAMA_URL}/api/tags", timeout=2).ok
        except Exception:
            return False

    def complete(self, system: str, user: str, max_tokens: int = 2000, temperature: float = 0.0) -> str:
        t0 = time.time()
        if self.provider == "anthropic":
            for attempt in range(4):
                try:
                    r = self.client.messages.create(
                        model=self.model, max_tokens=max_tokens, temperature=temperature,
                        system=system, messages=[{"role": "user", "content": user}])
                    break
                except Exception as e:  # rate limits / overload: back off and retry
                    if attempt == 3:
                        raise
                    time.sleep(2 ** attempt * 2)
            self.usage.input_tokens += r.usage.input_tokens
            self.usage.output_tokens += r.usage.output_tokens
            text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        else:
            r = requests.post(f"{OLLAMA_URL}/api/chat", timeout=600, json={
                "model": self.model, "stream": False, "format": "json",
                "options": {"temperature": temperature, "num_predict": max_tokens},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            r.raise_for_status()
            d = r.json()
            self.usage.input_tokens += d.get("prompt_eval_count", 0)
            self.usage.output_tokens += d.get("eval_count", 0)
            text = d["message"]["content"]
        self.usage.calls += 1
        self.usage.seconds += time.time() - t0
        return text

    def complete_json(self, system: str, user: str, max_tokens: int = 2000):
        return parse_json(self.complete(system, user, max_tokens))


def parse_json(text: str):
    """Parse the first JSON object or array in a model reply."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"(\{.*\}|\[.*\])", text, flags=re.S)
        if m:
            return json.loads(m.group(1))
        raise
