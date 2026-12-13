import React, { useRef, useState } from "react";
import { prettyContract } from "./util.js";

export default function Intake({ config, busy, onStart, playbook, setPlaybook }) {
  const [drag, setDrag] = useState(false);
  const [file, setFile] = useState(null);
  const input = useRef(null);

  const pick = (f) => {
    if (!f) return;
    if (!/\.(pdf|docx|txt)$/i.test(f.name)) return alert("ClauseGuard reads PDF, DOCX and TXT files.");
    setFile(f);
  };

  return (
    <main className="intake">
      <section className="intake-main">
        <h1>Review a contract</h1>
        <p className="lede">
          ClauseGuard reads the agreement, finds the clauses that carry risk, and checks each one against your
          playbook. Every finding quotes the contract, so you can verify it in one click.
        </p>

        <div
          className={`dropsheet ${drag ? "is-drag" : ""} ${file ? "has-file" : ""}`}
          onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files[0]); }}
        >
          <div className="dropsheet-lines" aria-hidden="true">
            <span /><span /><span /><span className="mark" /><span /><span />
          </div>
          {file ? (
            <div className="dropsheet-body">
              <p className="dropsheet-file">{file.name}</p>
              <p className="muted">{Math.round(file.size / 1024)} KB, ready to review</p>
              <div className="row">
                <button className="btn btn-primary" disabled={busy} onClick={() => onStart({ file })}>Review contract</button>
                <button className="btn btn-quiet" onClick={() => setFile(null)}>Choose a different file</button>
              </div>
            </div>
          ) : (
            <div className="dropsheet-body">
              <p className="dropsheet-file">Drop a contract here</p>
              <p className="muted">PDF, Word or plain text</p>
              <button className="btn btn-secondary" onClick={() => input.current.click()}>Choose file</button>
              <input ref={input} type="file" accept=".pdf,.docx,.txt" hidden onChange={(e) => pick(e.target.files[0])} />
            </div>
          )}
        </div>

        <details className="playbook">
          <summary>Playbook settings</summary>
          <p className="muted small">{config?.playbook.name}. These rules decide what is flagged red, amber or green.</p>
          <div className="playbook-grid">
            <label>
              <span>Minimum liability cap</span>
              <span className="inline-input">
                <input type="number" min="1" max="36" value={playbook.minCapMonths}
                       onChange={(e) => setPlaybook({ ...playbook, minCapMonths: Number(e.target.value) })} />
                months of fees
              </span>
            </label>
            <label>
              <span>Preferred governing law</span>
              <input type="text" value={playbook.preferredLaw}
                     onChange={(e) => setPlaybook({ ...playbook, preferredLaw: e.target.value })} />
            </label>
          </div>
        </details>
      </section>

      <aside className="intake-side">
        <h2>Or try a sample</h2>
        <ul className="samples">
          {(config?.samples || []).map((s) => {
            const n = prettyContract(s.name);
            return (
              <li key={s.name}>
                <button className="sample" disabled={busy} onClick={() => onStart({ sample: s.name })}>
                  <span className="sample-title">{n.title}</span>
                  <span className="sample-sub">{n.party || "CUAD contract"}, {s.kind}</span>
                </button>
              </li>
            );
          })}
        </ul>

        <h2>What it checks</h2>
        <ul className="checks">
          {(config?.clauses || []).map((c) => (
            <li key={c.key}><strong>{c.label}.</strong> {c.why}</li>
          ))}
        </ul>
        <p className="muted small disclaimer">AI-assisted first pass. A lawyer reviews every finding. Not legal advice.</p>
      </aside>
    </main>
  );
}
