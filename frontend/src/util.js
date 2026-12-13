export const LEVELS = ["red", "amber", "green"];
export const LEVEL_NAME = { red: "Must fix", amber: "Negotiate", green: "Acceptable" };
export const worst = (levels) => LEVELS.find((l) => levels.includes(l)) || null;

// "CENTRACKINTERNATIONALINC_10_29_1999_EX_10.3_WEB SITE HOSTING AGREEMENT.txt"
//   -> { title: "Web Site Hosting Agreement", party: "Centrackinternationalinc" }
export function prettyContract(name = "") {
  const base = name.replace(/\.(pdf|txt|docx)$/i, "");
  if (!base.includes("_")) return { title: base.replace(/^DEMO\s+/i, ""), party: /^DEMO/i.test(base) ? "Fictional demo contract" : "" };
  const parts = base.split("_");
  const company = parts[0];
  const type = parts[parts.length - 1];
  const tc = (s) => s.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
  return { title: tc(type), party: tc(company) };
}

// Effective level of a finding after the lawyer's decision
export const effLevel = (f, d) => (d?.decision === "edit" && d.level) || f.level;
export const isRejected = (d) => d?.decision === "reject";

export const bottomLine = (counts) =>
  counts.red ? "Do not sign as drafted" : counts.amber ? "Sign after negotiating the flagged terms" : "No major issues found";

export const reduceMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
