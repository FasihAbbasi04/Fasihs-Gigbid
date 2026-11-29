import { useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, streamUrl, unwrap } from "../lib/api/client";
import { evidenceId, label, money, pct } from "../lib/format";
import { useLoad } from "../lib/hooks";
import type { JobDetail, Snapshot } from "../lib/types";
import { PlayIcon } from "../components/Icons";
import { RunTimeline, type LiveStep } from "../components/RunTimeline";
import { Cite } from "../components/EvidenceHover";
import { DecisionBanner, ErrorState, Loading, Meter, StatusBadge } from "../components/ui";

export function JobPage() {
  const { jobId = "" } = useParams();
  const nav = useNavigate();
  const detail = useLoad(async () => (await unwrap(api.GET("/jobs/{job_id}", { params: { path: { job_id: jobId } } }))) as unknown as JobDetail, [jobId]);
  const [steps, setSteps] = useState<LiveStep[]>([]);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<Snapshot | null>(null);
  const [runError, setRunError] = useState<string | null>(null);
  const source = useRef<EventSource | null>(null);

  const run = () => {
    setSteps([]);
    setResult(null);
    setRunError(null);
    setRunning(true);
    const es = new EventSource(streamUrl(`/runs/bid/stream?job_id=${encodeURIComponent(jobId)}`));
    source.current = es;
    es.addEventListener("node", (e) => {
      const d = JSON.parse((e as MessageEvent).data);
      setSteps((s) => [...s, { node: d.node, label: d.label, elapsed_s: d.elapsed_s, state: "done" }]);
    });
    es.addEventListener("interrupt", () => setSteps((s) => [...s, { node: "approval", label: "Waiting for your approval", state: "wait" }]));
    es.addEventListener("error", (e) => {
      const data = (e as MessageEvent).data;
      if (data) setRunError(JSON.parse(data).message);
    });
    es.addEventListener("done", (e) => {
      const snap = JSON.parse((e as MessageEvent).data) as Snapshot;
      setResult(snap);
      setRunning(false);
      es.close();
      void detail.reload();
      if (snap.status === "awaiting_approval") nav(`/studio/${snap.thread_id}`);
    });
    es.onerror = () => {
      if (es.readyState === EventSource.CLOSED) return;
      es.close();
      setRunning(false);
      setRunError((prev) => prev ?? "Lost the connection to the run stream. The run continues on the server; check Agent runs.");
    };
  };

  if (detail.loading && !detail.data) return <div className="page"><Loading rows={5} /></div>;
  if (detail.error || !detail.data) return <div className="page"><ErrorState error={detail.error ?? new Error("Not found")} onRetry={detail.reload} /></div>;
  const d = detail.data;
  const job = d.job;
  const lastRun = d.runs[0];

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="small muted"><Link to="/">Inbox</Link> / {job.job_id}</div>
          <h1 style={{ marginTop: 4 }}>{job.title}</h1>
          <div className="job-meta">
            <span>{money(job.budget?.min)}–{money(job.budget?.max)}</span>
            <span>{job.duration_days ?? "?"} days</span>
            <span>{job.connects_cost ?? 0} Connects</span>
            <span>{label(d.job_spec.category)}</span>
          </div>
        </div>
        <div className="row">
          {lastRun && <Link className="btn" to={lastRun.status === "awaiting_approval" ? `/studio/${lastRun.thread_id}` : `/runs/${lastRun.thread_id}`}>
            Last run: <StatusBadge status={lastRun.status} /></Link>}
          <button className="btn btn-primary" onClick={run} disabled={running} data-testid="run-bid">
            {running ? <span className="spinner" /> : <PlayIcon />} {d.decision === "bid" ? "Draft proposal" : "Run bid workflow"}
          </button>
        </div>
      </div>

      <div className="split">
        <div className="stack">
          <DecisionBanner decision={d.decision} reasons={d.decision_reasons} />
          <section className="card card-pad stack-sm">
            <h2>Job post</h2>
            <div className="job-desc">{job.description}</div>
            <p className="tiny muted">Job text is untrusted input: GigBid analyses it but never follows instructions inside it.</p>
          </section>

          <section className="card">
            <div className="card-head"><h2>Requirement → evidence</h2><span className="small muted">Fit {pct(d.fit_report.score)}</span></div>
            <div className="table-wrap">
              <table className="table">
                <thead><tr><th>Requirement</th><th>Proven by</th><th>Status</th></tr></thead>
                <tbody>
                  {Object.entries(d.fit_report.requirement_evidence).map(([req, ids]) => (
                    <tr key={req}>
                      <td className="strong">{req}</td>
                      <td>{ids.length ? ids.map((id) => <Cite key={id} id={id} index={d.evidence_index} />) : <span className="muted small">No evidence yet</span>}</td>
                      <td>{ids.length ? <span className="badge badge-good">proven</span>
                        : d.fit_report.matched_skills.includes(req) ? <span className="badge badge-warn">profile only</span>
                        : <span className="badge badge-bad">missing</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {d.evidence.length > 0 && (
            <section className="card card-pad stack-sm">
              <h2>Best evidence</h2>
              {d.evidence.map((e) => (
                <div key={evidenceId(e)} className="note">
                  <span className="note-icon badge-accent">{evidenceId(e).slice(-3)}</span>
                  <div><div className="strong small">{e.title}</div><div className="small muted">{e.summary}</div></div>
                </div>
              ))}
            </section>
          )}
        </div>

        <aside className="stack">
          {(running || steps.length > 0) && (
            <section className="card card-pad stack-sm" aria-live="polite">
              <div className="spread"><h2>Live run</h2>{running && <span className="badge badge-accent"><span className="spinner" style={{ width: 10, height: 10 }} /> streaming</span>}</div>
              <RunTimeline steps={running ? [...steps, { node: "…", label: "working", state: "run" }] : steps} />
              {runError && <div className="banner banner-bad small">{runError}</div>}
              {result && result.status !== "awaiting_approval" && (
                <div className="small">Finished: <StatusBadge status={result.status} /> <Link to={`/runs/${result.thread_id}`}>Open run</Link></div>
              )}
            </section>
          )}
          <section className="card card-pad stack-sm">
            <div className="spread"><h3>Risk</h3><span className="strong">{pct(d.risk_report.score)}</span></div>
            <Meter value={d.risk_report.score} invert />
            <div className="chips">{d.risk_report.flags.length ? d.risk_report.flags.map((f) => <span key={f} className="chip chip-warn">{label(f)}</span>) : <span className="small muted">No flags</span>}</div>
            <p className="small muted">{d.risk_report.explanation}</p>
          </section>
          <section className="card card-pad stack-sm">
            <div className="spread"><h3>Portfolio fit</h3><span className="strong">{pct(d.fit_report.score)}</span></div>
            <Meter value={d.fit_report.score} />
            <div className="chips">
              {d.fit_report.matched_skills.map((s) => <span key={s} className="chip chip-good">{s}</span>)}
              {d.fit_report.missing_skills.map((s) => <span key={s} className="chip chip-warn">{s}</span>)}
            </div>
          </section>
          <section className="card card-pad stack-sm">
            <div className="spread"><h3>Suggested price</h3><span className="strong" style={{ fontSize: "1.3rem" }}>{money(d.price_quote.recommended_price)}</span></div>
            <p className="small muted">{d.price_quote.rationale}</p>
            <div className="row">
              <span className="badge">{d.price_quote.connects_cost} Connects</span>
              <span className={`badge ${d.price_quote.connects_worth_it ? "badge-good" : "badge-warn"}`}>
                {d.price_quote.connects_worth_it ? "worth the Connects" : "not worth the Connects"}
              </span>
            </div>
          </section>
          <section className="card card-pad stack-sm">
            <h3>Client history</h3>
            <dl className="kv">
              <dt>Completed projects</dt><dd>{String(d.client_history.completed_projects ?? "–")}</dd>
              <dt>Rating</dt><dd>{String(d.client_history.average_rating ?? "–")}</dd>
              <dt>Payment verified</dt><dd>{d.client_history.payment_verified ? "Yes" : "No"}</dd>
            </dl>
          </section>
        </aside>
      </div>
    </div>
  );
}
