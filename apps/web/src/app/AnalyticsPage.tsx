import { api, unwrap } from "../lib/api/client";
import { label, pct } from "../lib/format";
import { useLoad } from "../lib/hooks";
import { Empty, ErrorState, Loading, Stat } from "../components/ui";

interface Analytics {
  totals: { runs: number; submitted: number; connects_spent: number; decisions: Record<string, number> };
  by_category: { category: string; submitted: number; replied?: number; hired?: number; connects?: number; reply_rate: number | null; hire_rate: number | null }[];
  latency_s: Record<string, { p50: number | null; p95: number | null; n: number }>;
  cost_usd: Record<string, { mean: number; total: number }>;
  tokens: Record<string, { mean: number }>;
  unsupported_claims: { before: number; after: number; proposals: number };
  top_rejection_reasons: { reason: string; count: number }[];
}

function Bar({ value, max, tone = "var(--accent)" }: { value: number; max: number; tone?: string }) {
  return <div className="meter" style={{ height: 8 }}><span style={{ width: `${max ? (value / max) * 100 : 0}%`, background: tone }} /></div>;
}

export function AnalyticsPage() {
  const a = useLoad(async () => (await unwrap(api.GET("/analytics"))) as unknown as Analytics);
  if (a.loading && !a.data) return <div className="page"><Loading rows={4} /></div>;
  if (a.error || !a.data) return <div className="page"><ErrorState error={a.error ?? new Error("No data")} onRetry={a.reload} /></div>;
  const d = a.data;
  const decisions = Object.entries(d.totals.decisions);
  const maxDecision = Math.max(1, ...decisions.map(([, n]) => n));
  const bid = d.latency_s.bid;

  return (
    <div className="page">
      <div className="page-head"><div><h1>Analytics</h1><p>Measured from your own runs and marketplace events. Nothing here is estimated.</p></div></div>
      <div className="grid grid-4">
        <Stat label="Jobs analysed" value={d.totals.runs} />
        <Stat label="Proposals submitted" value={d.totals.submitted} />
        <Stat label="Connects spent" value={d.totals.connects_spent} />
        <Stat label="Run latency p95" value={bid?.p95 != null ? `${bid.p95}s` : "–"} hint={bid ? `p50 ${bid.p50}s · n=${bid.n}` : undefined} />
      </div>
      <div className="grid grid-2" style={{ marginTop: 16 }}>
        <section className="card card-pad stack-sm">
          <h2>Reply and hire rate by category</h2>
          {d.by_category.length === 0 ? <Empty title="No submitted proposals yet" /> : (
            <table className="table">
              <thead><tr><th>Category</th><th>Sent</th><th>Reply</th><th>Hire</th><th>Connects</th></tr></thead>
              <tbody>{d.by_category.map((c) => (
                <tr key={c.category}><td>{label(c.category)}</td><td>{c.submitted}</td><td>{c.reply_rate == null ? "–" : pct(c.reply_rate)}</td><td>{c.hire_rate == null ? "–" : pct(c.hire_rate)}</td><td>{c.connects ?? 0}</td></tr>
              ))}</tbody>
            </table>
          )}
        </section>
        <section className="card card-pad stack-sm">
          <h2>Recommendations</h2>
          {decisions.length === 0 ? <Empty title="No runs yet" /> : decisions.map(([k, n]) => (
            <div key={k}>
              <div className="spread small"><span>{label(k).toUpperCase()}</span><span className="strong">{n}</span></div>
              <Bar value={n} max={maxDecision} tone={k === "bid" ? "var(--good)" : k === "skip" ? "var(--bad)" : "var(--warn)"} />
            </div>
          ))}
        </section>
        <section className="card card-pad stack-sm">
          <h2>Grounding</h2>
          <p className="small muted">Unsupported claims across {d.unsupported_claims.proposals} drafts, before and after claim verification.</p>
          <div className="spread small"><span>Before verification</span><span className="strong">{d.unsupported_claims.before}</span></div>
          <Bar value={d.unsupported_claims.before} max={Math.max(1, d.unsupported_claims.before)} tone="var(--bad)" />
          <div className="spread small"><span>After verification</span><span className="strong">{d.unsupported_claims.after}</span></div>
          <Bar value={d.unsupported_claims.after} max={Math.max(1, d.unsupported_claims.before)} tone="var(--good)" />
        </section>
        <section className="card card-pad stack-sm">
          <h2>Cost and latency</h2>
          <table className="table">
            <thead><tr><th>Kind</th><th>p50</th><th>p95</th><th>Tokens</th><th>Cost</th></tr></thead>
            <tbody>{Object.entries(d.latency_s).map(([k, v]) => (
              <tr key={k}><td>{k === "bid" ? "per job" : "per reply"}</td><td>{v.p50}s</td><td>{v.p95}s</td><td>{d.tokens[k]?.mean ?? 0}</td><td>${(d.cost_usd[k]?.mean ?? 0).toFixed(4)}</td></tr>
            ))}</tbody>
          </table>
          <p className="tiny muted">Cost is 0 when no LLM is configured (rule-based mode).</p>
        </section>
        <section className="card card-pad stack-sm">
          <h2>Top rejection reasons</h2>
          {d.top_rejection_reasons.length === 0 ? <p className="small muted">No rejected drafts yet.</p>
            : d.top_rejection_reasons.map((r) => <div key={r.reason} className="spread small"><span>{r.reason}</span><span className="badge">{r.count}</span></div>)}
        </section>
      </div>
    </div>
  );
}
