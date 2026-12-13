"""Field extraction: pull the facts the playbook needs out of a clause.

Two extractors with the same output:
* rule based (regex): free, offline, transparent
* LLM: handles unusual wording; returns JSON that is validated before use

The LLM only extracts facts. The risk decision is made by plain rules in
playbook.py, which keeps results consistent and auditable.
"""
from __future__ import annotations

import re

WORD_NUM = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "eighteen": 18, "twenty": 20, "twenty-four": 24, "thirty": 30,
    "forty-five": 45, "forty": 40, "fifty": 50, "sixty": 60, "seventy-five": 75, "ninety": 90,
    "one hundred twenty": 120, "one hundred eighty": 180,
}
UNIT_DAYS = {"day": 1, "business day": 1, "week": 7, "month": 30, "year": 365}

STATES = ["Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware",
          "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky",
          "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi",
          "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico",
          "New York", "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania",
          "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont",
          "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming", "England", "England and Wales",
          "Hong Kong", "Ontario", "British Columbia", "Israel", "Germany", "Switzerland", "Singapore",
          "the People's Republic of China", "China", "India", "Japan", "France", "Netherlands", "Ireland"]

_num = r"(\d{1,4}|" + "|".join(sorted(map(re.escape, WORD_NUM), key=len, reverse=True)) + r")"
DUR_RE = re.compile(_num + r"(?:\s*\(\s*\d{1,4}\s*\))?\s*(business day|day|week|month|year)s?", re.I)
MONEY_RE = re.compile(r"(?:US\s?)?\$\s?([\d,]+(?:\.\d+)?)\s*(million|thousand|m\b|k\b)?", re.I)


def _to_int(s: str) -> int:
    s = s.lower()
    return int(s) if s.isdigit() else WORD_NUM.get(s, 0)


def durations(text: str) -> list[tuple[int, str, int]]:
    """List of (value, unit, value_in_days) found in text."""
    out = []
    for m in DUR_RE.finditer(text):
        v, unit = _to_int(m.group(1)), m.group(2).lower()
        if v:
            out.append((v, unit, v * UNIT_DAYS[unit]))
    return out


def money(text: str) -> list[float]:
    out = []
    for m in MONEY_RE.finditer(text):
        v = float(m.group(1).replace(",", "") or 0)
        mult = (m.group(2) or "").lower()
        v *= 1e6 if mult in ("million", "m") else 1e3 if mult in ("thousand", "k") else 1
        out.append(v)
    return out


def _sents_with(text: str, pattern: str) -> list[str]:
    """Sentences that match a cue, so numbers are read from the right sentence."""
    sents = re.split(r"(?<=[.;])\s+", text)
    return [s for s in sents if re.search(pattern, s, re.I)]


# ------------------------------------------------------------------ rules
def extract_rules(key: str, text: str) -> dict:
    t = text
    low = t.lower()
    f: dict = {}
    if key == "cap_on_liability":
        m = re.search(_num + r"(?:\s*\(\s*\d+\s*\))?\s*(month|year)s?[^.]{0,80}?(fees|amounts|paid|payable|charges)", t, re.I) \
            or re.search(r"(fees|amounts|paid|payable|charges)[^.]{0,120}?" + _num + r"(?:\s*\(\s*\d+\s*\))?\s*(month|year)s?", t, re.I)
        if m:
            g = [x for x in m.groups() if x]
            nums = [x for x in g if _to_int(x)]
            units = [x for x in g if x.lower() in ("month", "year")]
            if nums and units:
                f["cap_months"] = _to_int(nums[0]) * (12 if units[0].lower() == "year" else 1)
        amts = money(t)
        if amts:
            f["cap_amount_usd"] = max(amts)
        if re.search(r"(total|aggregate)?\s*(fees|amounts)\s+(paid|payable)[^.]{0,60}(under|pursuant to) this agreement", low) and "cap_months" not in f:
            f["cap_basis"] = "total fees under the agreement"
    elif key == "termination_for_convenience":
        cue = r"without cause|for convenience|for any reason|at any time|in its (sole )?discretion"
        sents = _sents_with(t, cue) or _sents_with(t, r"terminat")
        d = [x for s in sents if re.search(r"notice", s, re.I) for x in durations(s) if x[1] in ("day", "business day", "month")]
        if d:
            f["notice_days"] = d[0][2]
        f["without_cause"] = bool(re.search(cue, low))
    elif key == "renewal_term":
        auto = re.search(
            r"automatic(ally)?\s+(be\s+)?(renew|extend)|renew(ed|s)?\s+automatically|shall\s+(be\s+)?(renewed|extended)\s+for\s+(successive|additional)|successive\s+(one|1|two|2)?[\s(\d)-]*(year|month)",
            low)
        f["auto_renewal"] = bool(auto)
        m = auto or re.search(r"renew(ed|al)?\s+for", low)
        after = t[m.start(): m.start() + 160] if m else ""
        if re.search(r"year[- ]to[- ]year|annual(ly)? renew|one[- ]year (renewal|period|term)s?", after.lower()):
            f["renewal_period_days"] = 365
        else:
            d = [x for x in durations(after) if x[1] in ("month", "year")]
            if d:
                f["renewal_period_days"] = d[0][2]
    elif key == "notice_to_terminate_renewal":
        # prefer "<N days> before/prior to the end of the term"
        m = re.search(_num + r"(?:\s*\(\s*\d{1,4}\s*\))?\s*(business day|day|month)s?'?\s*(prior|before|in advance)", t, re.I)
        if m:
            v = _to_int(m.group(1))
            f["notice_days"] = v * UNIT_DAYS[m.group(2).lower()]
        else:
            notice = _sents_with(t, r"notice")
            sents = [s for s in notice if re.search(r"renew|term", s, re.I)] or notice
            d = [x for s in sents for x in durations(s) if x[1] in ("day", "business day", "month")]
            if d:
                f["notice_days"] = d[0][2]
    elif key == "non_compete":
        sc = " ".join(_sents_with(t, r"compet|engage in|similar business|restrict"))
        d = [x for x in durations(sc) if x[1] in ("month", "year")]
        if d:
            f["duration_years"] = round(max(x[2] for x in d) / 365, 1)
        f["worldwide"] = bool(re.search(r"worldwide|anywhere in the world|throughout the world", sc, re.I))
    elif key == "governing_law":
        found = None
        for s in sorted(STATES, key=len, reverse=True):
            if re.search(r"\b" + re.escape(s) + r"\b", t):
                found = s
                break
        if found:
            f["jurisdiction"] = found
    elif key == "anti_assignment":
        f["reasonable_consent"] = bool(re.search(r"not\s+(to\s+)?be\s+unreasonably\s+(withheld|delayed|conditioned)", low))
        f["affiliate_or_merger_exception"] = bool(re.search(r"affiliate|merger|acquisition|sale of (all|substantially)", low))
    elif key == "audit_rights":
        f["limited"] = bool(re.search(r"once (per|in any|a|each)|not more than (once|one)|annual|upon (reasonable|prior)|(\d+|thirty|ten|fifteen)\s*(\(\d+\)\s*)?(business )?days'? (prior )?(written )?notice", low))
    return f


# ------------------------------------------------------------------ LLM
FIELD_SPEC = {
    "cap_on_liability": '{"cap_months": int or null (cap expressed as months of fees), "cap_amount_usd": number or null}',
    "termination_for_convenience": '{"notice_days": int or null, "without_cause": bool, "who_can_terminate": "party name or both"}',
    "renewal_term": '{"auto_renewal": bool, "renewal_period_days": int or null}',
    "notice_to_terminate_renewal": '{"notice_days": int or null}',
    "non_compete": '{"duration_years": number or null, "worldwide": bool}',
    "governing_law": '{"jurisdiction": "state or country" or null}',
    "anti_assignment": '{"reasonable_consent": bool, "affiliate_or_merger_exception": bool}',
    "audit_rights": '{"limited": bool (true if limited by frequency or prior notice)}',
}


def extract_llm(client, key: str, text: str) -> dict:
    spec = FIELD_SPEC.get(key)
    if not spec:
        return {}
    system = "You extract facts from contract clauses. Reply with JSON only. Use null when the clause does not say."
    user = f"Clause type: {key}\nReturn JSON with this schema: {spec}\n\nClause text:\n{text}"
    try:
        d = client.complete_json(system, user, max_tokens=300)
        return {k: v for k, v in d.items() if v is not None} if isinstance(d, dict) else {}
    except Exception:
        return {}


def extract(key: str, text: str, client=None) -> dict:
    """Rule based first; LLM fills or overrides fields when a client is given."""
    f = extract_rules(key, text)
    if client is not None:
        f.update(extract_llm(client, key, text))
    return f
