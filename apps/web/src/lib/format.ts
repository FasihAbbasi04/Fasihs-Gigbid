export const money = (n: number | null | undefined): string =>
  n === null || n === undefined ? "–" : `$${Number(n).toLocaleString(undefined, { maximumFractionDigits: 0 })}`;

export const pct = (n: number | null | undefined): string => `${Math.round(Number(n ?? 0) * 100)}%`;

export const label = (s: string | null | undefined): string =>
  String(s ?? "").replace(/[_:]+/g, " ").replace(/\s+/g, " ").trim();

export const titleCase = (s: string): string => label(s).replace(/\b\w/g, (c) => c.toUpperCase());

export function ago(ts: number | null | undefined): string {
  if (!ts) return "";
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}

export const evidenceId = (e: { evidence_id?: string; id?: string }): string => String(e.evidence_id ?? e.id ?? "");

export const STATUS_TONE: Record<string, "good" | "warn" | "bad" | "info" | "accent" | ""> = {
  awaiting_approval: "warn",
  marketplace_unavailable: "bad",
  submitted: "good",
  sent: "good",
  approved: "good",
  rejected: "bad",
  recommended_skip: "",
  watching: "info",
  needs_attention: "bad",
  failed: "bad",
  running: "accent",
};
