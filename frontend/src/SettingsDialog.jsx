import React, { useEffect, useRef, useState } from "react";

export default function SettingsDialog({ settings, llmAvailable, onSave, onClose }) {
  const [s, setS] = useState(settings);
  const ref = useRef(null);
  useEffect(() => { ref.current?.showModal(); }, []);

  return (
    <dialog ref={ref} className="dialog" onClose={onClose} aria-labelledby="settings-title">
      <form method="dialog" onSubmit={(e) => { e.preventDefault(); onSave(s); }}>
        <h2 id="settings-title">Connect Claude</h2>
        <p className="muted small">
          Without a key, ClauseGuard runs fully offline with the baseline model. With a key you can use the Claude and
          cascade engines and ask questions about the contract.
          {llmAvailable && " A key is already set on the server."}
        </p>

        <fieldset className="radio-row">
          <legend>Model provider</legend>
          <label><input type="radio" checked={s.provider === "anthropic"} onChange={() => setS({ ...s, provider: "anthropic" })} /> Anthropic API</label>
          <label><input type="radio" checked={s.provider === "ollama"} onChange={() => setS({ ...s, provider: "ollama" })} /> Local model (Ollama)</label>
        </fieldset>

        {s.provider === "anthropic" && (
          <label className="field">
            <span>Anthropic API key</span>
            <input type="password" autoComplete="off" value={s.apiKey} placeholder="sk-ant-…"
                   onChange={(e) => setS({ ...s, apiKey: e.target.value })} />
            <span className="muted small">Kept in this browser tab only and sent to your local server.</span>
          </label>
        )}
        {s.provider === "ollama" && (
          <p className="muted small">Contracts stay on this machine. Start Ollama and pull the model set in .env (OLLAMA_MODEL).</p>
        )}

        <label className="check">
          <input type="checkbox" checked={s.llmExtract} onChange={(e) => setS({ ...s, llmExtract: e.target.checked })} />
          Use the model to read clause details (cap amounts, notice periods)
        </label>

        <label className="field">
          <span>Reviewer name for the memo</span>
          <input value={s.reviewer} onChange={(e) => setS({ ...s, reviewer: e.target.value })} placeholder="Optional" />
        </label>

        <div className="row end">
          <button type="button" className="btn btn-quiet" onClick={onClose}>Cancel</button>
          <button type="submit" className="btn btn-primary">Save settings</button>
        </div>
      </form>
    </dialog>
  );
}
