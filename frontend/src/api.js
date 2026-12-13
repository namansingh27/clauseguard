// Thin client for the FastAPI backend. The API key (if any) lives only in memory
// in this tab and is sent as a header to the local server.
let settings = { apiKey: "", provider: "anthropic" };
export const setApiSettings = (s) => (settings = { ...settings, ...s });

const headers = (json = false) => {
  const h = { "x-provider": settings.provider };
  if (settings.apiKey) h["x-api-key"] = settings.apiKey;
  if (json) h["content-type"] = "application/json";
  return h;
};

async function check(res) {
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try { msg = (await res.json()).detail || msg; } catch {}
    throw new Error(msg);
  }
  return res;
}

export async function getConfig() {
  return (await check(await fetch("/api/config", { headers: headers() }))).json();
}

export async function runReview({ file, sample, engine, llmExtract, minCapMonths, preferredLaw }) {
  const fd = new FormData();
  if (file) fd.append("file", file);
  if (sample) fd.append("sample", sample);
  fd.append("engine", engine);
  fd.append("llm_extract", llmExtract ? "true" : "false");
  if (minCapMonths) fd.append("min_cap_months", String(minCapMonths));
  if (preferredLaw) fd.append("preferred_law", preferredLaw);
  return (await check(await fetch("/api/review", { method: "POST", body: fd, headers: headers() }))).json();
}

const post = async (url, body) =>
  check(await fetch(url, { method: "POST", headers: headers(true), body: JSON.stringify(body) }));

export const askContract = async (review_id, question) => (await post("/api/ask", { review_id, question })).json();
export const memoPreview = async (review_id, decisions, reviewer) =>
  (await post("/api/memo/preview", { review_id, decisions, reviewer })).json();
export const saveFeedback = async (review_id, decisions, reviewer) =>
  (await post("/api/feedback", { review_id, decisions, reviewer })).json();

export async function downloadMemo(review_id, decisions, reviewer, fmt) {
  const res = await post("/api/memo", { review_id, decisions, reviewer, fmt });
  const blob = await res.blob();
  const cd = res.headers.get("content-disposition") || "";
  const name = (cd.match(/filename="([^"]+)"/) || [])[1] || `Review memo.${fmt}`;
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: name });
  document.body.appendChild(a);
  a.click();
  a.remove();
}
