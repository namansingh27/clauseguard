"""Deterministic risk rules. The LLM never decides the risk level: it only
finds clauses and extracts facts. These rules turn facts into red / amber /
green so the same contract always gets the same rating, and every rating can
be explained line by line."""
from __future__ import annotations

LEVEL_ORDER = {"red": 0, "amber": 1, "green": 2, "info": 3}


def _r(level, message, recommendation=""):
    return {"level": level, "message": message, "recommendation": recommendation}


def assess(key: str, fields: dict, pb: dict) -> dict:
    """Risk for a clause that IS present."""
    R = pb["rules"].get(key, {})
    if key == "cap_on_liability":
        m, amt = fields.get("cap_months"), fields.get("cap_amount_usd")
        if m is not None:
            if m < R["red_if_months_below"]:
                return _r("red", f"Liability capped at only {m} months of fees.",
                          f"Ask for a cap of at least {R['amber_if_months_below']} months of fees.")
            if m < R["amber_if_months_below"]:
                return _r("amber", f"Liability capped at {m} months of fees, below the {R['amber_if_months_below']} month standard.",
                          f"Negotiate up to {R['amber_if_months_below']} months of fees.")
            return _r("green", f"Liability cap of {m} months of fees meets the playbook.")
        if amt:
            if amt < R["amber_if_amount_below"]:
                return _r("amber", f"Liability capped at ${amt:,.0f}.",
                          f"Confirm the cap covers realistic losses; playbook prefers at least ${R['amber_if_amount_below']:,.0f}.")
            return _r("green", f"Liability cap of ${amt:,.0f} meets the playbook.")
        if fields.get("cap_basis"):
            return _r("green", f"Liability capped at {fields['cap_basis']}.")
        return _r(R["unknown_level"], "A liability cap exists but its amount could not be read automatically.",
                  "Lawyer to confirm the cap amount.")
    if key == "uncapped_liability":
        return _r(R["present_level"], R["message"], "Make sure carve outs are mutual and limited to serious claims.")
    if key == "termination_for_convenience":
        d = fields.get("notice_days")
        if d is not None and d < R["red_if_notice_days_below"]:
            return _r("red", f"A party can terminate without cause on only {d} days' notice.",
                      "Ask for longer notice and a mutual termination right.")
        extra = f" Notice period: {d} days." if d else ""
        return _r(R["present_level"], R["message"] + extra, "Ask for a mutual right with at least 30 days' notice.")
    if key == "renewal_term":
        if fields.get("auto_renewal"):
            return _r(R["auto_renewal_level"], R["message_auto"], "Ask for renewal by mutual written agreement, or a short opt out window.")
        return _r(R["no_auto_renewal_level"], "Renewal is not automatic.")
    if key == "notice_to_terminate_renewal":
        d = fields.get("notice_days")
        if d is None:
            return _r(R["unknown_level"], "Notice needed to stop renewal could not be read automatically.", "Lawyer to confirm the opt out deadline.")
        if d >= R["red_if_days_at_least"]:
            return _r("red", f"Must give {d} days' notice to stop renewal. Easy to miss.",
                      "Shorten to 30 days, or require a renewal reminder from the vendor.")
        if d >= R["amber_if_days_at_least"]:
            return _r("amber", f"Must give {d} days' notice to stop renewal.", "Calendar the deadline; ask for 30 days.")
        return _r("green", f"Opt out notice of {d} days is reasonable.")
    if key == "change_of_control":
        return _r(R["present_level"], R["message"], "Carve out internal reorganisations and require consent not to be unreasonably withheld.")
    if key == "anti_assignment":
        if fields.get("reasonable_consent") and R.get("green_if_reasonable_consent"):
            return _r("green", "Assignment needs consent, but consent cannot be unreasonably withheld.")
        return _r(R["present_level"], R["message"], "Add: consent not to be unreasonably withheld; free assignment to affiliates and acquirers.")
    if key == "non_compete":
        yrs = fields.get("duration_years")
        if (yrs and yrs > R["red_if_years_above"]) or (fields.get("worldwide") and R.get("red_if_worldwide")):
            why = []
            if yrs and yrs > R["red_if_years_above"]:
                why.append(f"{yrs} years")
            if fields.get("worldwide"):
                why.append("worldwide scope")
            return _r("red", f"Broad non-compete ({', '.join(why)}).", "Narrow duration, territory and product scope.")
        return _r(R["present_level"], R["message"], "Confirm it only binds the other party, or narrow the scope.")
    if key == "exclusivity":
        return _r(R["present_level"], R["message"], "Add minimum performance levels and an exit if they are missed.")
    if key == "ip_ownership_assignment":
        return _r(R["present_level"], R["message"], "Client should own deliverables it pays for; each side keeps its pre-existing IP.")
    if key == "governing_law":
        j = fields.get("jurisdiction")
        if not j:
            return _r("amber", "Governing law clause found but the jurisdiction could not be read.", "Lawyer to confirm.")
        if j in pb.get("preferred_governing_law", []):
            return _r(R["preferred_level"], f"Governed by {j} law (preferred).")
        return _r(R["other_level"], f"Governed by {j} law, not a preferred jurisdiction.",
                  f"Ask for {' or '.join(pb.get('preferred_governing_law', [])[:2])} law.")
    if key == "audit_rights":
        if fields.get("limited"):
            return _r(R["limited_level"], "Audit rights are limited by notice or frequency.")
        return _r(R["unlimited_level"], R["message"], "Limit to once a year, on 30 days' notice, at the auditor's cost.")
    if key == "insurance":
        return _r(R["present_level"], "Insurance requirement present.")
    return _r("info", "Clause found.")


def missing_checks(present: set, pb: dict) -> list[dict]:
    """Risks from clauses that are NOT in the contract."""
    out = []
    for key, R in pb["rules"].items():
        if key not in present and "missing_level" in R:
            out.append({"key": key, **_r(R["missing_level"], R.get("missing_message", f"No {key} clause found."),
                                         "Consider adding this clause.")})
    return out


def overall_risk(levels: list[str]) -> str:
    reds, ambers = levels.count("red"), levels.count("amber")
    if reds:
        return "High"
    if ambers >= 3:
        return "Medium"
    return "Low"
