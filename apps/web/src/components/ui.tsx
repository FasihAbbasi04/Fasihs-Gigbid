import type { ReactNode } from "react";
import { label, pct, STATUS_TONE } from "../lib/format";
import type { Decision } from "../lib/types";
import { AlertIcon } from "./Icons";

export function Badge({ tone = "", children, title }: { tone?: string; children: ReactNode; title?: string }) {
  return <span className={`badge ${tone ? `badge-${tone}` : ""}`} title={title}>{children}</span>;
}

export function StatusBadge({ status }: { status: string }) {
  const tone = STATUS_TONE[status] ?? "";
  return <Badge tone={tone}><span className="dot" />{label(status)}</Badge>;
}

export function DecisionBadge({ decision }: { decision: Decision | string | undefined }) {
  const tone = decision === "bid" ? "good" : decision === "skip" ? "bad" : decision === "watch" ? "warn" : "";
  return <Badge tone={tone}>{String(decision ?? "–").toUpperCase()}</Badge>;
}

export function RiskBadge({ score, flags }: { score: number; flags?: string[] }) {
  const tone = score > 0.7 ? "bad" : score > 0.4 ? "warn" : "good";
  const text = score > 0.7 ? "High risk" : score > 0.4 ? "Medium risk" : "Low risk";
  return <Badge tone={tone} title={(flags ?? []).map(label).join(", ")}>{text} · {pct(score)}</Badge>;
}

export function Meter({ value, invert = false }: { value: number; invert?: boolean }) {
  const v = Math.max(0, Math.min(1, value || 0));
  const bad = invert ? v > 0.7 : v < 0.6;
  const mid = invert ? v > 0.4 : v < 0.8;
  const color = bad ? "var(--bad)" : mid ? "var(--warn)" : "var(--good)";
  return <div className="meter" role="meter" aria-valuenow={Math.round(v * 100)} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${v * 100}%`, background: color }} /></div>;
}

export function ScoreRing({ value, label: text }: { value: number; label: string }) {
  const v = Math.round(Math.max(0, Math.min(1, value)) * 100);
  const ring = v >= 80 ? "var(--good)" : v >= 60 ? "var(--accent)" : v >= 45 ? "var(--warn)" : "var(--bad)";
  return (
    <div className="score-ring" style={{ ["--v" as string]: v, ["--ring" as string]: ring }} aria-label={`${text} ${v}%`} title={text}>
      <span>{v}</span>
    </div>
  );
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty">
      <h3>{title}</h3>
      {children && <p className="small">{children}</p>}
      {action && <div style={{ marginTop: 14 }}>{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  const unavailable = (error as { code?: string }).code === "marketplace_unavailable";
  return (
    <div className={`banner ${unavailable ? "banner-bad" : "banner-warn"}`} role="alert">
      <AlertIcon />
      <div style={{ flex: 1 }}>
        <div className="strong">{unavailable ? "Marketplace unavailable" : "Something went wrong"}</div>
        <div className="small">{error.message}</div>
      </div>
      {onRetry && <button className="btn btn-sm" onClick={onRetry}>Retry</button>}
    </div>
  );
}

export function Loading({ rows = 3 }: { rows?: number }) {
  return (
    <div className="stack-sm" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => <div key={i} className="skeleton" style={{ height: 54 }} />)}
    </div>
  );
}

export function DecisionBanner({ decision, reasons }: { decision: Decision | undefined; reasons: string[] }) {
  if (!decision) return null;
  return (
    <div className={`decision decision-${decision}`} data-testid="decision">
      <div>
        <div className="verdict">{decision.toUpperCase()}</div>
        <div className="tiny muted">recommendation</div>
      </div>
      <ul>{reasons.map((r) => <li key={r}>{r}</li>)}</ul>
    </div>
  );
}

export function Stat({ label: text, value, hint }: { label: string; value: ReactNode; hint?: ReactNode }) {
  return (
    <div className="card stat">
      <div className="label">{text}</div>
      <div className="value">{value}</div>
      {hint && <div className="tiny muted">{hint}</div>}
    </div>
  );
}
