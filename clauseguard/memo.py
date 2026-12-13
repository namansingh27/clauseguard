"""Turn a review into a partner-ready memo (Markdown or Word)."""
from __future__ import annotations

import io
from datetime import date

ICON = {"red": "RED", "amber": "AMBER", "green": "GREEN"}


def _cite(f: dict) -> str:
    ev = f.get("evidence") or {}
    where = f"page {ev['page']}" if ev.get("page") else f"paragraph {ev.get('para_idx', '?') + 1}"
    return where


def build_markdown(review: dict, reviewer: str = "", decisions: dict | None = None) -> str:
    decisions = decisions or {}
    fs = []
    for f in review["findings"]:
        d = decisions.get(f["key"], {})
        if d.get("decision") == "reject":
            continue
        fs.append({**f, "level": d.get("level") or f["level"]})
    reds = [f for f in fs if f["level"] == "red"]
    ambers = [f for f in fs if f["level"] == "amber"]
    greens = [f for f in fs if f["level"] == "green"]
    bottom = ("Do not sign as drafted." if reds else
              "Can sign after negotiating the points below." if ambers else "No major issues found.")
    L = [f"# Contract Review Memo: {review['contract']}", "",
         f"**Date:** {date.today():%B %d, %Y}  ",
         f"**Playbook:** {review['playbook']}  ",
         f"**Overall risk:** {review['overall_risk']} "
         f"({len(reds)} red, {len(ambers)} amber, {len(greens)} green)", "",
         f"## Bottom line", bottom, ""]

    def section(title, items):
        if not items:
            return
        L.append(f"## {title}")
        for i, f in enumerate(items, 1):
            L.append(f"**{i}. {f['label']}** ({_cite(f) if f['present'] else 'missing'})  ")
            L.append(f"{f['message']}  ")
            if f.get("recommendation"):
                L.append(f"*Ask for:* {f['recommendation']}  ")
            if f.get("evidence"):
                L.append(f"> \"{f['evidence']['quote'][:600]}\"")
            note = decisions.get(f["key"], {}).get("note")
            if note:
                L.append(f"*Reviewer note:* {note}")
            L.append("")

    section("Must fix before signing (red)", reds)
    section("Negotiate or confirm (amber)", ambers)
    if greens:
        L.append("## Acceptable (green)")
        L += [f"* **{f['label']}:** {f['message']}" for f in greens]
        L.append("")
    L += ["---",
          f"*AI-assisted first pass by ClauseGuard ({review['engine']}). Every quote was verified against the "
          f"contract text. Findings must be reviewed by a licensed attorney.*"
          + (f" *Reviewed by {reviewer}.*" if reviewer else "")]
    return "\n".join(L)


def build_docx(review: dict, reviewer: str = "", decisions: dict | None = None) -> bytes:
    import docx
    from docx.shared import Pt, RGBColor

    md = build_markdown(review, reviewer, decisions)
    d = docx.Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(11)
    colors = {"red": RGBColor(0xC0, 0x1E, 0x1E), "amber": RGBColor(0xB2, 0x6B, 0x00), "green": RGBColor(0x1E, 0x7B, 0x34)}
    cur = None
    for line in md.splitlines():
        s = line.rstrip()
        if s.startswith("# "):
            d.add_heading(s[2:], level=1)
        elif s.startswith("## "):
            d.add_heading(s[3:], level=2)
            cur = "red" if "(red)" in s else "amber" if "(amber)" in s else "green" if "(green)" in s else None
        elif s.startswith("> "):
            p = d.add_paragraph(s[2:])
            p.paragraph_format.left_indent = Pt(18)
            p.runs[0].italic = True
        elif s.startswith("* "):
            _rich(d.add_paragraph(style="List Bullet"), s[2:])
        elif s == "---":
            d.add_paragraph("")
        elif s:
            p = d.add_paragraph()
            _rich(p, s.rstrip(" "))
            if cur and s.startswith("**") and p.runs:
                p.runs[0].font.color.rgb = colors[cur]
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _rich(p, text: str):
    """Minimal **bold** and *italic* support."""
    import re
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", text):
        if part.startswith("**"):
            p.add_run(part[2:-2]).bold = True
        elif part.startswith("*") and len(part) > 2:
            p.add_run(part[1:-1]).italic = True
        elif part:
            p.add_run(part)
