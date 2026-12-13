"""Stores lawyer decisions (accept / edit / reject) in DuckDB. Over time this
becomes a labeled dataset for measuring real world accuracy and retraining."""
from __future__ import annotations

from datetime import datetime

import duckdb

from .config import FEEDBACK_DB


def _con():
    FEEDBACK_DB.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(FEEDBACK_DB))
    con.execute("""CREATE TABLE IF NOT EXISTS feedback (
        ts TIMESTAMP, contract VARCHAR, engine VARCHAR, clause VARCHAR,
        ai_level VARCHAR, decision VARCHAR, final_level VARCHAR, note VARCHAR, reviewer VARCHAR)""")
    return con


def save(review: dict, decisions: dict, reviewer: str = "") -> int:
    con = _con()
    n = 0
    for f in review["findings"]:
        d = decisions.get(f["key"])
        if not d or not d.get("decision"):
            continue
        con.execute("INSERT INTO feedback VALUES (?,?,?,?,?,?,?,?,?)", [
            datetime.now(), review["contract"], review["engine"], f["key"], f["level"],
            d["decision"], d.get("level") or f["level"], d.get("note", ""), reviewer])
        n += 1
    con.close()
    return n


def summary():
    con = _con()
    df = con.execute("""SELECT clause, count(*) AS reviewed,
        avg(CASE WHEN decision='reject' THEN 0 ELSE 1 END) AS acceptance_rate,
        avg(CASE WHEN decision='edit' THEN 1 ELSE 0 END) AS edit_rate
        FROM feedback GROUP BY clause ORDER BY reviewed DESC""").df()
    con.close()
    return df
