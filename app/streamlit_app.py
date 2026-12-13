"""ClauseGuard: AI contract review assistant (Streamlit UI).

Run from the project root:
    streamlit run app/streamlit_app.py
"""
import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

from clauseguard import feedback
from clauseguard.config import SAMPLES_DIR, load_clauses, load_playbook
from clauseguard.engines.baseline import MODEL_PATH
from clauseguard.llm_client import LLMClient
from clauseguard.memo import build_docx, build_markdown
from clauseguard.pipeline import ENGINES, available_engines, get_engine, review_contract
from clauseguard.qa import ask
from clauseguard.segment import load_document

st.set_page_config(page_title="ClauseGuard", page_icon="⚖️", layout="wide")

COLOR = {"red": "#C62828", "amber": "#B26A00", "green": "#2E7D32"}
DOT = {"red": "🔴", "amber": "🟡", "green": "🟢"}

st.markdown("""
<style>
.cg-badge {display:inline-block;padding:2px 10px;border-radius:12px;color:white;font-size:0.8rem;font-weight:600}
.cg-quote {border-left:4px solid #999;padding:6px 12px;background:rgba(127,127,127,0.08);font-style:italic;margin:6px 0}
.cg-para {padding:6px 10px;margin:4px 0;border-left:4px solid transparent;font-size:0.88rem;line-height:1.45}
.cg-tag {font-size:0.72rem;font-weight:700;margin-right:6px}
</style>""", unsafe_allow_html=True)

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.title("⚖️ ClauseGuard")
    st.caption("AI first-pass contract review. A lawyer makes every final call.")
    provider = st.radio("LLM provider", ["anthropic", "ollama"], horizontal=True,
                        help="Ollama runs a local model so client contracts never leave this machine.")
    api_key = st.text_input("Anthropic API key (optional)", type="password",
                            help="Leave empty to use ANTHROPIC_API_KEY from .env, or run offline with the baseline engine.") or None
    engines = available_engines(api_key, provider)
    engine_name = st.selectbox("Review engine", engines, format_func=lambda e: ENGINES[e],
                               index=engines.index("cascade") if "cascade" in engines else 0)
    llm_ok = LLMClient.available(provider, api_key)
    use_llm_extract = st.checkbox("Use LLM to extract clause details", value=llm_ok, disabled=not llm_ok)
    if not llm_ok:
        st.info("No LLM connected: running fully offline with the baseline model. Add an API key to unlock Claude engines and Q&A.")

    st.divider()
    pb = load_playbook()
    st.subheader("Playbook")
    st.caption(pb["name"])
    pb["preferred_governing_law"] = st.multiselect(
        "Preferred governing law", sorted(set(pb["preferred_governing_law"] + ["California", "Texas", "Illinois", "England"])),
        default=pb["preferred_governing_law"])
    pb["rules"]["cap_on_liability"]["amber_if_months_below"] = st.slider(
        "Minimum liability cap (months of fees)", 1, 24, pb["rules"]["cap_on_liability"]["amber_if_months_below"])
    reviewer = st.text_input("Reviewer name", "")

# ------------------------------------------------------------------ input
st.header("Contract review")
if not MODEL_PATH.exists():
    st.error("Baseline model not found. Run `python scripts/build_dataset.py` then `python scripts/train_baseline.py`.")
    st.stop()

c1, c2 = st.columns([3, 2])
with c1:
    up = st.file_uploader("Upload a contract (PDF, DOCX or TXT)", type=["pdf", "docx", "txt"])
with c2:
    samples = sorted(SAMPLES_DIR.glob("*.pdf")) + sorted(SAMPLES_DIR.glob("*.txt"))
    pick = st.selectbox("...or try a sample CUAD contract", ["(none)"] + [s.name for s in samples])

doc = None
if up is not None:
    doc = load_document(up.name, up.getvalue())
elif pick != "(none)":
    p = SAMPLES_DIR / pick
    doc = load_document(p.name, p.read_bytes())

if doc and st.button("Run review", type="primary", width="stretch"):
    with st.spinner(f"Reviewing with {ENGINES[engine_name]}..."):
        try:
            eng = get_engine(engine_name, api_key=api_key, provider=provider)
            client = LLMClient(provider, api_key=api_key) if (use_llm_extract and llm_ok) else None
            st.session_state.review = review_contract(doc, eng, pb, extractor_client=client)
            st.session_state.decisions = {}
            st.session_state.qa = []
        except Exception as e:
            st.error(f"Review failed: {e}")

r = st.session_state.get("review")
if not r:
    st.info("Upload a contract or pick a sample, then click **Run review**.")
    with st.expander("What does ClauseGuard check?"):
        st.table(pd.DataFrame([{"Clause": c["label"], "Why it matters": c["why_it_matters"]} for c in load_clauses()]))
    st.stop()

decisions = st.session_state.setdefault("decisions", {})

# ------------------------------------------------------------------ dashboard
st.subheader(r["contract"])
risk_color = {"High": "#C62828", "Medium": "#B26A00", "Low": "#2E7D32"}[r["overall_risk"]]
m = st.columns(6)
m[0].markdown(f"**Overall risk**<br><span class='cg-badge' style='background:{risk_color};font-size:1.1rem'>{r['overall_risk']}</span>",
              unsafe_allow_html=True)
m[1].metric("🔴 Red", r["counts"]["red"])
m[2].metric("🟡 Amber", r["counts"]["amber"])
m[3].metric("🟢 Green", r["counts"]["green"])
m[4].metric("Review time", f"{r['seconds']:.2f}s", help=f"{r['n_words']:,} words, {r['n_paragraphs']} paragraphs")
m[5].metric("LLM cost", f"${r['llm_cost_usd']:.3f}", help=f"{r['llm_calls']} LLM calls")
if r["dropped_unverified"]:
    st.warning(f"🛡️ Grounding check rejected {len(r['dropped_unverified'])} model finding(s) whose quotes were not found in the contract.")
if r.get("routed_share") is not None:
    st.caption(f"Cascade sent {r['routed_share']:.0%} of paragraphs to the LLM; the rest were handled by the local model.")

tabs = st.tabs(["Risk table", "Evidence & review", "Clause map", "Memo", "Ask this contract", "Feedback log"])


def loc(f):
    ev = f.get("evidence")
    if not ev:
        return "Not found"
    return f"Page {ev['page']}" if ev.get("page") else f"Para {ev['para_idx'] + 1}"


# ---- risk table
with tabs[0]:
    rows = [{"Risk": f"{DOT[f['level']]} {f['level'].title()}", "Clause": f["label"], "Finding": f["message"],
             "Ask for": f.get("recommendation", ""), "Where": loc(f),
             "Review": decisions.get(f["key"], {}).get("decision", "pending")} for f in r["findings"]]
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True,
                 column_config={"Finding": st.column_config.TextColumn(width="large"),
                                "Ask for": st.column_config.TextColumn(width="large")})

# ---- evidence + human review
with tabs[1]:
    st.caption("Accept, edit or reject each finding. Rejected findings are left out of the memo.")
    for f in r["findings"]:
        k = f["key"]
        with st.expander(f"{DOT[f['level']]} {f['label']}: {f['message']}", expanded=f["level"] == "red"):
            st.markdown(f"*Why it matters:* {f['why_it_matters']}")
            if f.get("recommendation"):
                st.markdown(f"**Ask for:** {f['recommendation']}")
            ev = f.get("evidence")
            if ev:
                st.markdown(f"<div class='cg-quote'>“{html.escape(ev['quote'])}”</div>", unsafe_allow_html=True)
                st.caption(f"✅ Quote verified in contract · {loc(f)} · confidence {ev['confidence']:.2f} · engine: {ev['source']}")
                with st.popover("Full paragraph"):
                    st.write(ev["paragraph"])
                if f["fields"]:
                    st.json(f["fields"], expanded=False)
                for o in f["other_evidence"]:
                    st.caption(f"Also found at {'page ' + str(o['page']) if o.get('page') else 'para ' + str(o['para_idx'] + 1)}: “{o['quote'][:200]}”")
            else:
                st.caption("This clause was not found in the contract.")
            d = decisions.setdefault(k, {})
            cols = st.columns([2, 1, 3])
            d["decision"] = cols[0].radio("Decision", ["accept", "edit", "reject"], key=f"dec_{k}", horizontal=True,
                                          index=["accept", "edit", "reject"].index(d.get("decision", "accept")))
            if d["decision"] == "edit":
                d["level"] = cols[1].selectbox("Level", ["red", "amber", "green"], key=f"lvl_{k}",
                                               index=["red", "amber", "green"].index(f["level"]))
            else:
                d.pop("level", None)
            d["note"] = cols[2].text_input("Note", key=f"note_{k}", value=d.get("note", ""))
    if st.button("Save review decisions"):
        n = feedback.save(r, decisions, reviewer)
        st.success(f"Saved {n} decisions to the feedback log.")

# ---- clause map
with tabs[2]:
    only = st.toggle("Show only flagged paragraphs", value=True)
    by_para = {}
    for f in r["findings"]:
        for ev in ([f["evidence"]] if f.get("evidence") else []) + f["other_evidence"]:
            by_para.setdefault(ev["para_idx"], []).append(f)
    out = []
    for p in r["paragraphs"]:
        fs = by_para.get(p["idx"], [])
        if only and not fs:
            continue
        worst = min((f["level"] for f in fs), key=["red", "amber", "green"].index, default=None)
        border = COLOR.get(worst, "transparent")
        tags = "".join(f"<span class='cg-tag' style='color:{COLOR[f['level']]}'>{html.escape(f['label'].upper())}</span>" for f in fs)
        where = f"p.{p['page']} · " if p.get("page") else ""
        out.append(f"<div class='cg-para' style='border-left-color:{border}'><span style='opacity:.5;font-size:.72rem'>{where}¶{p['idx'] + 1}</span> {tags}<br>{html.escape(p['text'])}</div>")
    with st.container(height=600):
        st.markdown("".join(out) or "No flagged paragraphs.", unsafe_allow_html=True)

# ---- memo
with tabs[3]:
    md = build_markdown(r, reviewer, decisions)
    c = st.columns(2)
    stem = Path(r["contract"]).stem[:60]
    c[0].download_button("⬇️ Download memo (.docx)", build_docx(r, reviewer, decisions),
                         file_name=f"Review memo {stem}.docx", width="stretch")
    c[1].download_button("⬇️ Download memo (.md)", md, file_name=f"Review memo {stem}.md", width="stretch")
    st.markdown(md)

# ---- grounded Q&A
with tabs[4]:
    st.caption("Answers come only from this contract, with a verified quote. If it's not in the contract, it says so.")
    q = st.text_input("Ask a question about this contract", placeholder="Can we terminate early if they miss deadlines?")
    if q and st.button("Ask"):
        client = LLMClient(provider, api_key=api_key) if llm_ok else None
        st.session_state.qa.insert(0, (q, ask(q, r["paragraphs"], client)))
    for q_, a in st.session_state.get("qa", []):
        st.markdown(f"**Q: {q_}**")
        st.markdown(a["answer"])
        if a.get("quote"):
            src = a.get("source") or {}
            st.markdown(f"<div class='cg-quote'>“{html.escape(a['quote'])}”</div>", unsafe_allow_html=True)
            st.caption(f"✅ Verified · ¶{src.get('idx', 0) + 1}" + (f" · page {src['page']}" if src.get("page") else ""))
        elif a.get("passages"):
            for p in a["passages"][:3]:
                st.caption(f"¶{p['idx'] + 1}: {p['text'][:400]}")
        st.divider()

# ---- feedback stats
with tabs[5]:
    st.caption("Every accept / edit / reject is stored in DuckDB. This becomes the real world accuracy report.")
    try:
        s = feedback.summary()
        st.dataframe(s, hide_index=True, width="stretch") if len(s) else st.write("No decisions saved yet.")
    except Exception as e:
        st.write(f"Feedback log unavailable: {e}")
