import React, { useEffect, useMemo, useState } from "react";
import { askContract, downloadMemo, memoPreview, saveFeedback } from "./api.js";
import { LEVELS, LEVEL_NAME, bottomLine, effLevel, isRejected } from "./util.js";

export default function ReviewPane(props) {
  const [tab, setTab] = useState("findings");
  return (
    <section className="review-pane" aria-label="Review">
      <Summary {...props} />
      <div className="tabs" role="tablist">
        {[["findings", "Findings"], ["ask", "Ask the contract"], ["memo", "Memo"]].map(([id, label]) => (
          <button key={id} role="tab" aria-selected={tab === id} className={`tab ${tab === id ? "is-on" : ""}`}
                  onClick={() => setTab(id)}>{label}</button>
        ))}
      </div>
      <div className="tab-body">
        {tab === "findings" && <Findings {...props} />}
        {tab === "ask" && <Ask {...props} />}
        {tab === "memo" && <Memo {...props} />}
      </div>
    </section>
  );
}

function useCounts(review, decisions) {
  return useMemo(() => {
    const c = { red: 0, amber: 0, green: 0 };
    review.findings.forEach((f) => { if (!isRejected(decisions[f.key])) c[effLevel(f, decisions[f.key])]++; });
    return c;
  }, [review, decisions]);
}

function Summary({ review, decisions }) {
  const c = useCounts(review, decisions);
  const total = c.red + c.amber + c.green || 1;
  const risk = c.red ? "High" : c.amber >= 3 ? "Medium" : "Low";
  return (
    <div className="summary">
      <div className="summary-head">
        <div>
          <p className={`risk risk-${risk.toLowerCase()}`}>{risk} risk</p>
          <p className="verdict">{bottomLine(c)}</p>
        </div>
        <dl className="tally">
          {LEVELS.map((l) => (
            <div key={l} className={`tally-${l}`}><dt>{LEVEL_NAME[l]}</dt><dd>{c[l]}</dd></div>
          ))}
        </dl>
      </div>
      <div className="riskbar" aria-hidden="true">
        {LEVELS.map((l) => <span key={l} className={`rb-${l}`} style={{ flexGrow: c[l] / total }} />)}
      </div>
      <p className="meta">
        Reviewed {review.n_words.toLocaleString()} words in {review.seconds.toFixed(2)}s with {review.engine}
        {review.llm_cost_usd > 0 && `, LLM cost $${review.llm_cost_usd.toFixed(3)}`}.
        {review.dropped_unverified.length > 0 &&
          ` The quote check rejected ${review.dropped_unverified.length} finding${review.dropped_unverified.length > 1 ? "s" : ""} not found in the text.`}
        {review.routed_share != null && ` ${Math.round(review.routed_share * 100)}% of paragraphs needed Claude.`}
      </p>
    </div>
  );
}

const FILTERS = [["all", "All"], ["red", "Must fix"], ["amber", "Negotiate"], ["green", "Acceptable"], ["missing", "Not in contract"]];

function Findings({ review, decisions, setDecisions, selected, onSelect, reviewer }) {
  const [filter, setFilter] = useState("all");
  const [saved, setSaved] = useState("");
  const decided = review.findings.filter((f) => decisions[f.key]?.decision).length;

  const shown = review.findings.filter((f) => {
    const l = effLevel(f, decisions[f.key]);
    if (filter === "all") return true;
    if (filter === "missing") return !f.present;
    return l === filter && f.present;
  });

  useEffect(() => {
    if (selected) document.getElementById(`f-${selected}`)?.scrollIntoView({ block: "nearest" });
  }, [selected]);

  const setD = (k, patch) => setDecisions((d) => ({ ...d, [k]: { ...d[k], ...patch } }));

  const save = async () => {
    const r = await saveFeedback(review.id, decisions, reviewer);
    setSaved(`Saved ${r.saved} decisions to the feedback log.`);
  };

  return (
    <>
      <div className="filterbar">
        <div className="seg" role="group" aria-label="Filter findings">
          {FILTERS.map(([id, label]) => (
            <button key={id} aria-pressed={filter === id} className={filter === id ? "is-on" : ""}
                    onClick={() => setFilter(id)}>{label}</button>
          ))}
        </div>
        <p className="progress"><strong>{decided}</strong> of {review.findings.length} reviewed</p>
      </div>

      <ol className="findings">
        {shown.map((f) => {
          const d = decisions[f.key] || {};
          const lvl = effLevel(f, d);
          const open = selected === f.key;
          return (
            <li key={f.key} id={`f-${f.key}`} className={`finding f-${lvl} ${open ? "is-open" : ""} ${isRejected(d) ? "is-rejected" : ""}`}>
              <button className="finding-head" aria-expanded={open} onClick={() => onSelect(open ? null : f.key)}>
                <span className={`dot dot-${lvl}`} aria-label={LEVEL_NAME[lvl]} />
                <span className="finding-title">{f.label}</span>
                {d.decision && <span className={`stamp stamp-${d.decision}`}>{{ accept: "Accepted", edit: "Changed", reject: "Rejected" }[d.decision]}</span>}
                <span className="finding-msg">{f.message}</span>
              </button>
              {open && (
                <div className="finding-body">
                  {f.recommendation && <p className="askfor"><strong>Ask for:</strong> {f.recommendation}</p>}
                  {f.evidence ? (
                    <figure className="evidence">
                      <blockquote>{f.evidence.quote}</blockquote>
                      <figcaption>
                        <span className="verified">Quote found in contract</span>
                        {f.evidence.page ? `, page ${f.evidence.page}` : `, paragraph ${f.evidence.para_idx + 1}`}
                        {f.other_evidence?.length > 0 && `. Also appears in ${f.other_evidence.length} more place${f.other_evidence.length > 1 ? "s" : ""}.`}
                      </figcaption>
                    </figure>
                  ) : (
                    <p className="muted">This clause was not found anywhere in the contract.</p>
                  )}
                  {Object.keys(f.fields || {}).length > 0 && (
                    <dl className="facts">
                      {Object.entries(f.fields).map(([k, v]) => (
                        <div key={k}><dt>{k.replace(/_/g, " ")}</dt><dd>{String(v)}</dd></div>
                      ))}
                    </dl>
                  )}
                  <p className="why">{f.why_it_matters}</p>
                  <div className="decide">
                    <button className={`btn btn-small ${d.decision === "accept" ? "is-on" : ""}`}
                            onClick={() => setD(f.key, { decision: "accept", level: undefined })}>Accept</button>
                    <label className={`btn btn-small select-btn ${d.decision === "edit" ? "is-on" : ""}`}>
                      <select aria-label="Change level" value={d.decision === "edit" ? d.level : ""}
                              onChange={(e) => setD(f.key, { decision: "edit", level: e.target.value })}>
                        <option value="" disabled>Change level</option>
                        {LEVELS.map((l) => <option key={l} value={l}>{LEVEL_NAME[l]}</option>)}
                      </select>
                    </label>
                    <button className={`btn btn-small btn-reject ${d.decision === "reject" ? "is-on" : ""}`}
                            onClick={() => setD(f.key, { decision: "reject", level: undefined })}>Reject</button>
                  </div>
                  <input className="note" placeholder="Note for the memo (optional)" value={d.note || ""}
                         onChange={(e) => setD(f.key, { note: e.target.value })} />
                </div>
              )}
            </li>
          );
        })}
        {!shown.length && <li className="empty">Nothing in this group.</li>}
      </ol>

      <div className="pane-foot">
        <button className="btn btn-secondary" onClick={save} disabled={!decided}>Save decisions</button>
        {saved && <span className="muted small">{saved}</span>}
      </div>
    </>
  );
}

function Ask({ review, onJump, llmAvailable }) {
  const [q, setQ] = useState("");
  const [items, setItems] = useState([]);
  const [busy, setBusy] = useState(false);
  const suggestions = ["Can the vendor end the contract early?", "What happens if the company is acquired?", "Which state's law applies?"];

  const go = async (question) => {
    if (!question.trim()) return;
    setBusy(true);
    try {
      const a = await askContract(review.id, question);
      setItems((x) => [{ q: question, a }, ...x]);
      setQ("");
    } catch (e) {
      setItems((x) => [{ q: question, a: { answer: e.message } }, ...x]);
    } finally { setBusy(false); }
  };

  return (
    <div className="ask">
      <p className="muted small">
        Answers come only from this contract, with a quote you can check.
        {!llmAvailable && " Claude isn't connected, so you'll see the most relevant passages instead of a written answer."}
      </p>
      <form className="ask-form" onSubmit={(e) => { e.preventDefault(); go(q); }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about this contract" aria-label="Question" />
        <button className="btn btn-primary" disabled={busy || !q.trim()}>{busy ? "Asking" : "Ask"}</button>
      </form>
      {!items.length && (
        <div className="suggest">
          {suggestions.map((s) => <button key={s} className="chip" onClick={() => go(s)}>{s}</button>)}
        </div>
      )}
      {items.map(({ q, a }, i) => (
        <div className="qa" key={i}>
          <p className="qa-q">{q}</p>
          <p className="qa-a">{a.answer}</p>
          {a.quote && a.source && (
            <button className="qa-quote" onClick={() => onJump(a.source.idx)}>
              <blockquote>{a.quote}</blockquote>
              <span className="verified">Quote found in contract, paragraph {a.source.idx + 1}. Show in document</span>
            </button>
          )}
          {!a.quote && a.passages?.slice(0, 3).map((p) => (
            <button key={p.idx} className="qa-quote passage" onClick={() => onJump(p.idx)}>
              <blockquote>{p.text.slice(0, 280)}{p.text.length > 280 ? "…" : ""}</blockquote>
              <span className="muted small">Paragraph {p.idx + 1}{p.page ? `, page ${p.page}` : ""}. Show in document</span>
            </button>
          ))}
        </div>
      ))}
    </div>
  );
}

function Memo({ review, decisions, reviewer }) {
  const [md, setMd] = useState("");
  useEffect(() => { memoPreview(review.id, decisions, reviewer).then((r) => setMd(r.markdown)); }, [review, decisions, reviewer]);
  return (
    <div className="memo">
      <div className="row">
        <button className="btn btn-primary" onClick={() => downloadMemo(review.id, decisions, reviewer, "docx")}>Download Word memo</button>
        <button className="btn btn-quiet" onClick={() => downloadMemo(review.id, decisions, reviewer, "md")}>Download Markdown</button>
      </div>
      <p className="muted small">Rejected findings are left out. Changed levels and your notes are included.</p>
      <div className="memo-paper"><MiniMarkdown text={md} /></div>
    </div>
  );
}

// Minimal renderer for the memo format produced by the backend
function MiniMarkdown({ text }) {
  const inline = (s) => s.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g).map((p, i) =>
    p.startsWith("**") ? <strong key={i}>{p.slice(2, -2)}</strong> : p.startsWith("*") && p.length > 2 ? <em key={i}>{p.slice(1, -1)}</em> : p);
  return text.split("\n").map((l, i) => {
    const s = l.trimEnd();
    if (s.startsWith("# ")) return <h3 key={i}>{s.slice(2)}</h3>;
    if (s.startsWith("## ")) return <h4 key={i}>{s.slice(3)}</h4>;
    if (s.startsWith("> ")) return <blockquote key={i}>{s.slice(2)}</blockquote>;
    if (s.startsWith("* ")) return <p key={i} className="li">{inline(s.slice(2))}</p>;
    if (s === "---") return <hr key={i} />;
    return s ? <p key={i}>{inline(s)}</p> : null;
  });
}
