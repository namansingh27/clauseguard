import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getConfig, runReview, setApiSettings } from "./api.js";
import Intake from "./Intake.jsx";
import DocumentPane from "./DocumentPane.jsx";
import ReviewPane from "./ReviewPane.jsx";
import SettingsDialog from "./SettingsDialog.jsx";
import { effLevel, isRejected, prettyContract } from "./util.js";

export default function App() {
  const [config, setConfig] = useState(null);
  const [configError, setConfigError] = useState("");
  const [settings, setSettings] = useState({ apiKey: "", provider: "anthropic", llmExtract: false, reviewer: "" });
  const [showSettings, setShowSettings] = useState(false);
  const [engine, setEngine] = useState("baseline");
  const [playbook, setPlaybook] = useState({ minCapMonths: 12, preferredLaw: "New York, New Jersey, Delaware" });
  const [review, setReview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [decisions, setDecisions] = useState({});
  const [selected, setSelected] = useState(null);      // finding key
  const [flashPara, setFlashPara] = useState(null);    // paragraph idx to flash (Q&A jumps)
  const lastRun = useRef(null);

  const loadConfig = useCallback(async () => {
    try {
      const c = await getConfig();
      setConfig(c);
      setConfigError("");
      setPlaybook({ minCapMonths: c.playbook.min_cap_months, preferredLaw: c.playbook.preferred_governing_law.join(", ") });
      setEngine((e) => (c.engines.some((x) => x.id === e) ? e : c.engines.find((x) => x.id === "cascade")?.id || c.engines[0].id));
    } catch (e) {
      setConfigError("Can't reach the ClauseGuard server. Start it with: uvicorn app.api:app --reload");
    }
  }, []);

  useEffect(() => { loadConfig(); }, [loadConfig]);

  const applySettings = (s) => {
    setSettings(s);
    setApiSettings({ apiKey: s.apiKey, provider: s.provider });
    loadConfig();
  };

  const start = async (input) => {
    lastRun.current = input;
    setBusy(true);
    setError("");
    try {
      const r = await runReview({ ...input, engine, llmExtract: settings.llmExtract, ...playbook });
      setReview(r);
      setDecisions({});
      setSelected(r.findings.find((f) => f.present)?.key || null);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  // paragraph idx -> marks [{key, label, level, start, end}]
  const marks = useMemo(() => {
    const m = {};
    if (!review) return m;
    for (const f of review.findings) {
      const d = decisions[f.key];
      if (!f.present || isRejected(d)) continue;
      for (const ev of [f.evidence, ...(f.other_evidence || [])].filter(Boolean)) {
        (m[ev.para_idx] ||= []).push({ key: f.key, label: f.label, level: effLevel(f, d), start: ev.q_start, end: ev.q_end });
      }
    }
    return m;
  }, [review, decisions]);

  const name = review ? prettyContract(review.contract) : null;

  return (
    <div className="app">
      <header className="topbar">
        <button className="brand" onClick={() => setReview(null)} aria-label="ClauseGuard home">
          <svg width="22" height="22" viewBox="0 0 32 32" aria-hidden="true">
            <rect width="32" height="32" rx="6" fill="currentColor" />
            <path d="M9 8h11l4 4v12H9z" fill="var(--paper)" />
            <rect x="12" y="15" width="9" height="3" fill="var(--amber-mark)" />
          </svg>
          <span>ClauseGuard</span>
        </button>
        {review && (
          <div className="doc-title" title={review.contract}>
            <span className="doc-title-main">{name.title}</span>
            {name.party && <span className="doc-title-sub">{name.party}</span>}
          </div>
        )}
        <div className="topbar-actions">
          {config && (
            <label className="engine-select">
              <span>Engine</span>
              <select value={engine} onChange={(e) => setEngine(e.target.value)}>
                {config.engines.map((e) => <option key={e.id} value={e.id}>{e.label}</option>)}
              </select>
            </label>
          )}
          {review && (
            <button className="btn btn-quiet" onClick={() => start(lastRun.current)} disabled={busy}>
              Re-run review
            </button>
          )}
          <button className="btn btn-quiet" onClick={() => setShowSettings(true)}>
            {config?.llm_available ? "Claude connected" : "Connect Claude"}
          </button>
          {review && <button className="btn btn-primary" onClick={() => setReview(null)}>New review</button>}
        </div>
      </header>

      {configError && <div className="banner banner-error" role="alert">{configError}</div>}
      {error && <div className="banner banner-error" role="alert">{error}</div>}

      {!review ? (
        <Intake config={config} busy={busy} onStart={start} playbook={playbook} setPlaybook={setPlaybook} engine={engine} />
      ) : (
        <main className="workspace">
          <DocumentPane
            review={review}
            marks={marks}
            selected={selected}
            flashPara={flashPara}
            onSelect={setSelected}
          />
          <ReviewPane
            review={review}
            decisions={decisions}
            setDecisions={setDecisions}
            selected={selected}
            onSelect={(k) => { setFlashPara(null); setSelected(k); }}
            onJump={(idx) => { setSelected(null); setFlashPara({ idx, t: Date.now() }); }}
            reviewer={settings.reviewer}
            llmAvailable={config?.llm_available}
          />
        </main>
      )}

      {busy && <ReviewingOverlay engine={config?.engines.find((e) => e.id === engine)?.label} />}
      {showSettings && (
        <SettingsDialog settings={settings} llmAvailable={config?.llm_available}
                        onSave={(s) => { applySettings(s); setShowSettings(false); }}
                        onClose={() => setShowSettings(false)} />
      )}
    </div>
  );
}

function ReviewingOverlay({ engine }) {
  const steps = ["Reading the contract", "Finding key clauses", "Checking every quote against the text", "Applying the playbook"];
  const [i, setI] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setI((x) => Math.min(x + 1, steps.length - 1)), 700);
    return () => clearInterval(t);
  }, []);
  return (
    <div className="overlay" role="status" aria-live="polite">
      <div className="overlay-card">
        <p className="overlay-title">Reviewing with {engine || "the selected engine"}</p>
        <ol className="steps">
          {steps.map((s, k) => (
            <li key={s} className={k < i ? "done" : k === i ? "now" : ""}>{s}</li>
          ))}
        </ol>
      </div>
    </div>
  );
}
