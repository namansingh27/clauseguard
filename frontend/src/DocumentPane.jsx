import React, { useEffect, useRef } from "react";
import { reduceMotion, worst } from "./util.js";

// Split a paragraph into segments; each segment knows which findings cover it.
function segments(text, ms) {
  if (!ms?.length) return [{ text, marks: [] }];
  const cuts = new Set([0, text.length]);
  ms.forEach((m) => { cuts.add(Math.max(0, m.start)); cuts.add(Math.min(text.length, m.end)); });
  const pts = [...cuts].sort((a, b) => a - b);
  const out = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const [a, b] = [pts[i], pts[i + 1]];
    if (a === b) continue;
    out.push({ text: text.slice(a, b), marks: ms.filter((m) => m.start <= a && m.end >= b) });
  }
  return out;
}

export default function DocumentPane({ review, marks, selected, flashPara, onSelect }) {
  const refs = useRef({});
  const scroller = useRef(null);

  const scrollTo = (idx) => {
    // wait one frame so the document layout has settled before scrolling
    requestAnimationFrame(() => {
      const el = refs.current[idx];
      if (el) el.scrollIntoView({ block: "center", behavior: reduceMotion() ? "auto" : "smooth" });
    });
  };

  useEffect(() => {
    if (!selected) return;
    const f = review.findings.find((x) => x.key === selected);
    if (f?.evidence) scrollTo(f.evidence.para_idx);
  }, [selected, review]);

  useEffect(() => { if (flashPara) scrollTo(flashPara.idx); }, [flashPara]);

  // group paragraphs by page (PDFs); plain text is a single sheet
  const pages = [];
  for (const p of review.paragraphs) {
    const pg = p.page || 1;
    if (!pages.length || pages[pages.length - 1].page !== pg) pages.push({ page: pg, paras: [] });
    pages[pages.length - 1].paras.push(p);
  }
  const hasPages = review.paragraphs.some((p) => p.page);

  return (
    <section className="doc-pane" ref={scroller} aria-label="Contract text">
      {pages.map((pg) => (
        <article className="sheet" key={pg.page}>
          {hasPages && <p className="sheet-page">Page {pg.page}</p>}
          {pg.paras.map((p) => {
            const ms = marks[p.idx] || [];
            const lvl = worst(ms.map((m) => m.level));
            const isFlash = flashPara?.idx === p.idx;
            const keys = [...new Map(ms.map((m) => [m.key, m])).values()];
            return (
              <div key={p.idx}
                   ref={(el) => (refs.current[p.idx] = el)}
                   className={`para ${lvl ? `has-${lvl}` : ""} ${isFlash ? "is-flash" : ""}`}
                   data-flash={isFlash ? flashPara.t : undefined}>
                <p className="para-text">
                  {segments(p.text, ms).map((s, i) => {
                    if (!s.marks.length) return <React.Fragment key={i}>{s.text}</React.Fragment>;
                    const l = worst(s.marks.map((m) => m.level));
                    const active = s.marks.some((m) => m.key === selected);
                    return (
                      <mark key={`${i}-${active ? selected : ""}`}
                            className={`hl hl-${l} ${active ? "is-active" : ""}`}
                            onClick={() => onSelect(s.marks[0].key)}
                            title={s.marks.map((m) => m.label).join(", ")}>
                        {s.text}
                      </mark>
                    );
                  })}
                </p>
                {keys.length > 0 && (
                  <div className="flags">
                    {keys.map((m) => (
                      <button key={m.key}
                              className={`flag flag-${m.level} ${m.key === selected ? "is-active" : ""}`}
                              onClick={() => onSelect(m.key)}>
                        {m.label}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </article>
      ))}
    </section>
  );
}
