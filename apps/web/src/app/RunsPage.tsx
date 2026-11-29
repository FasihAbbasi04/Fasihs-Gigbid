import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, unwrap } from "../lib/api/client";
import { ago, label } from "../lib/format";
import { useLoad } from "../lib/hooks";
import type { RunRow, Snapshot, TraceRow } from "../lib/types";
import { RunTimeline, stepsFromTrace } from "../components/RunTimeline";
import { DecisionBanner, Empty, ErrorState, Loading, StatusBadge } from "../components/ui";

export function RunsPage() {
  const runs = useLoad(async () => (await unwrap(api.GET("/runs", { params: { query: {} } }))) as unknown as { runs: RunRow[] }, [], 15000);
  return (
    <div className="page">
      <div className="page-head"><div><h1>Agent runs</h1><p>Every graph thread, with its node-by-node trace and checkpoints.</p></div></div>
      <div className="card">
        {runs.loading && !runs.data ? <div className="card-pad"><Loading /></div>
          : runs.error ? <div className="card-pad"><ErrorState error={runs.error} onRetry={runs.reload} /></div>
          : !runs.data?.runs.length ? <Empty title="No runs yet">Open a job and run the bid workflow.</Empty>
          : (
            <div className="table-wrap">
              <table className="table">
                <thead><tr><th>Run</th><th>Kind</th><th>Decision</th><th>Status</th><th>Updated</th></tr></thead>
                <tbody>
                  {runs.data.runs.map((r) => (
                    <tr key={r.thread_id}>
                      <td><Link to={`/runs/${r.thread_id}`} className="strong">{r.title}</Link><div className="tiny muted mono">{r.thread_id}</div></td>
                      <td>{r.kind}</td>
                      <td>{label(String(r.summary.decision ?? r.summary.intent ?? "–"))}</td>
                      <td><StatusBadge status={r.status} /></td>
                      <td className="small muted">{ago(r.updated_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
      </div>
    </div>
  );
}

interface Checkpoint { checkpoint_id: string; next: string[]; step: number; created_at: string }

export function RunPage() {
  const { threadId = "" } = useParams();
  const run = useLoad(async () => (await unwrap(api.GET("/runs/{thread_id}", { params: { path: { thread_id: threadId } } }))) as unknown as Snapshot & { trace: TraceRow[] }, [threadId]);
  const history = useLoad(async () => (await unwrap(api.GET("/runs/{thread_id}/history", { params: { path: { thread_id: threadId } } }))) as unknown as { checkpoints: Checkpoint[] }, [threadId]);
  const [msg, setMsg] = useState<string | null>(null);

  const replay = async (cp: Checkpoint) => {
    setMsg(null);
    try {
      await unwrap(api.POST("/runs/{thread_id}/replay/{checkpoint_id}", { params: { path: { thread_id: threadId, checkpoint_id: cp.checkpoint_id } } }));
      setMsg(`Replayed from step ${cp.step} (before ${cp.next.join(", ") || "end"}).`);
      await Promise.all([run.reload(), history.reload()]);
    } catch (e) {
      setMsg((e as Error).message);
    }
  };

  if (run.loading && !run.data) return <div className="page"><Loading rows={5} /></div>;
  if (run.error || !run.data) return <div className="page"><ErrorState error={run.error ?? new Error("Run not found")} /></div>;
  const r = run.data;
  const totals = r.trace.reduce((a, t) => ({ ms: a.ms + (t.event === "end" ? t.duration_ms ?? 0 : 0), tokens: a.tokens + t.tokens, cost: a.cost + t.cost_usd }), { ms: 0, tokens: 0, cost: 0 });

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="small muted"><Link to="/runs">Agent runs</Link> / <span className="mono">{threadId}</span></div>
          <h1 style={{ marginTop: 4 }}>{r.title}</h1>
          <div className="job-meta"><span>{Math.round(totals.ms)} ms in nodes</span><span>{totals.tokens} tokens</span><span>${totals.cost.toFixed(4)}</span><span>{r.values.steps ?? 0} steps</span></div>
        </div>
        <div className="row">
          <StatusBadge status={r.status} />
          {r.kind === "bid" && r.values.proposal_draft && <Link className="btn btn-primary btn-sm" to={`/studio/${threadId}`}>Open in studio</Link>}
        </div>
      </div>
      <div className="split">
        <div className="stack">
          {r.kind === "bid" && <DecisionBanner decision={r.values.decision} reasons={r.values.decision_reasons ?? []} />}
          <section className="card">
            <div className="card-head"><h2>Execution trace</h2><span className="tiny muted">PII masked</span></div>
            <div className="table-wrap">
              <table className="table">
                <thead><tr><th>Node</th><th>Event</th><th>ms</th><th>Tokens</th><th>Output</th></tr></thead>
                <tbody>
                  {r.trace.filter((t) => t.event !== "start").map((t) => (
                    <tr key={t.id}>
                      <td className="strong small">{label(t.node)}</td>
                      <td className="small">{label(t.event)}</td>
                      <td className="small">{t.duration_ms ? Math.round(t.duration_ms) : "–"}</td>
                      <td className="small">{t.tokens || "–"}</td>
                      <td className="tiny mono" style={{ maxWidth: 360 }}>
                        {t.data ? <details><summary>{Object.keys(t.data).join(", ") || "—"}</summary><pre style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify(t.data, null, 2).slice(0, 2500)}</pre></details> : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
        <aside className="stack">
          <section className="card card-pad stack-sm"><h2>Timeline</h2><RunTimeline steps={stepsFromTrace(r.trace)} /></section>
          <section className="card card-pad stack-sm">
            <h2>Checkpoints</h2>
            <p className="tiny muted">Every step is checkpointed. Replay re-runs the job from any earlier node.</p>
            {msg && <div className="banner banner-info small">{msg}</div>}
            {(history.data?.checkpoints ?? []).slice(0, 14).map((cp) => (
              <div key={cp.checkpoint_id} className="spread small">
                <span>Step {cp.step} · before <strong>{cp.next.join(", ") || "end"}</strong></span>
                {cp.next.length > 0 && !cp.next.includes("approval") && <button className="btn btn-sm" onClick={() => replay(cp)}>Replay</button>}
              </div>
            ))}
          </section>
        </aside>
      </div>
    </div>
  );
}
