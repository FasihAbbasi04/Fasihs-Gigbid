import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, unwrap } from "../lib/api/client";
import { ago, evidenceId, label, money } from "../lib/format";
import { useLoad } from "../lib/hooks";
import type { Evidence, Snapshot, TraceRow } from "../lib/types";
import { ClaimSpan } from "../components/EvidenceHover";
import { ShieldIcon } from "../components/Icons";
import { DecisionBanner, ErrorState, Loading, StatusBadge } from "../components/ui";

type Mode = "view" | "edit" | "reject";

export function StudioPage() {
  const { threadId = "" } = useParams();
  const run = useLoad(async () => (await unwrap(api.GET("/runs/{thread_id}", { params: { path: { thread_id: threadId } } }))) as unknown as Snapshot & { trace: TraceRow[] }, [threadId]);
  const [mode, setMode] = useState<Mode>("view");
  const [draft, setDraft] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const values = run.data?.values;
  const index = useMemo(() => {
    const map: Record<string, Evidence> = {};
    for (const e of values?.evidence ?? []) map[evidenceId(e)] = e;
    return map;
  }, [values?.evidence]);

  const decide = async (body: { action: "approve" | "edit" | "reject"; edited_cover_letter?: string; reason?: string }) => {
    setBusy(true);
    setError(null);
    try {
      const snap = (await unwrap(api.POST("/approvals/{thread_id}", { params: { path: { thread_id: threadId } }, body }))) as unknown as Snapshot;
      run.setData({ ...(run.data as Snapshot & { trace: TraceRow[] }), ...snap });
      setMode("view");
      setReason("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const retry = async () => {
    setBusy(true);
    setError(null);
    try {
      const snap = (await unwrap(api.POST("/approvals/{thread_id}/retry", { params: { path: { thread_id: threadId } } }))) as unknown as Snapshot;
      run.setData({ ...(run.data as Snapshot & { trace: TraceRow[] }), ...snap });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  if (run.loading && !run.data) return <div className="page"><Loading rows={6} /></div>;
  if (run.error || !run.data || !values) return <div className="page"><ErrorState error={run.error ?? new Error("Run not found")} onRetry={run.reload} /></div>;

  const snap = run.data;
  const interrupt = snap.interrupt;
  const proposal = values.proposal_draft;
  const claims = (interrupt?.claims ?? values.claim_verification ?? []);
  const verdict = values.compliance_verdict;
  const critique = values.critique;
  const preview = interrupt?.dry_run_preview;
  const waiting = interrupt?.kind === "proposal_approval";
  const queued = interrupt?.kind === "marketplace_unavailable";
  const history = values.approval_history ?? [];

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="small muted"><Link to="/">Inbox</Link> / <Link to={`/jobs/${snap.job_id}`}>{snap.job_id}</Link> / studio</div>
          <h1 style={{ marginTop: 4 }}>{snap.title}</h1>
        </div>
        <div className="row"><StatusBadge status={snap.status} /><Link className="btn btn-sm" to={`/runs/${threadId}`}>Agent run</Link></div>
      </div>

      {!proposal ? (
        <div className="stack">
          <DecisionBanner decision={values.decision} reasons={values.decision_reasons ?? []} />
          <p className="muted">No proposal was drafted for this job.</p>
        </div>
      ) : (
        <div className="split">
          <div className="stack">
            <section className="card">
              <div className="card-head">
                <h2>Proposal draft</h2>
                <div className="row">
                  <span className="tiny muted">by {label(proposal.generated_by ?? "template")}</span>
                  {waiting && mode === "view" && <button className="btn btn-sm" onClick={() => { setDraft(proposal.cover_letter); setMode("edit"); }}>Edit draft</button>}
                </div>
              </div>
              {mode === "edit" ? (
                <div className="card-pad stack-sm">
                  <label className="field">
                    <span>Edit the cover letter</span>
                    <textarea value={draft} onChange={(e) => setDraft(e.target.value)} rows={10} data-testid="draft-editor" />
                    <small>Your edit is diffed, re-checked by the Compliance Guard, and repeated edits teach style memory.</small>
                  </label>
                  <div className="row">
                    <button className="btn btn-primary" disabled={busy || !draft.trim()} onClick={() => decide({ action: "edit", edited_cover_letter: draft })}>Save edit &amp; re-check</button>
                    <button className="btn btn-ghost" onClick={() => setMode("view")}>Cancel</button>
                  </div>
                </div>
              ) : (
                <>
                  <div className="letter" data-testid="letter">
                    {claims.length ? claims.map((c, i) => <ClaimSpan key={i} claim={c} index={index} />) : proposal.cover_letter}
                  </div>
                  <div className="card-pad" style={{ paddingTop: 0 }}>
                    <div className="legend">
                      <span><i style={{ background: "var(--good)" }} />supported by evidence</span>
                      <span><i style={{ background: "var(--warn)" }} />partly supported</span>
                      <span><i style={{ background: "var(--bad)" }} />unsupported</span>
                      <span>hover a highlighted sentence or citation to see the evidence</span>
                    </div>
                  </div>
                </>
              )}
            </section>

            {proposal.screening_answers.length > 0 && (
              <section className="card card-pad stack-sm">
                <h3>Screening questions</h3>
                {proposal.screening_answers.map((a) => <div key={a} className="note small"><span className="note-icon badge-warn">?</span>{a}</div>)}
              </section>
            )}

            <section className="card card-pad stack-sm">
              <h3>Reviewer comments</h3>
              {(values.claims_removed ?? []).map((c) => (
                <div key={c} className="note small"><span className="note-icon badge-bad">✂</span><div><strong>Removed unsupported claim:</strong> “{c}”</div></div>
              ))}
              {critique && (
                <div className="note small">
                  <span className={`note-icon ${critique.status === "passed" ? "badge-good" : "badge-warn"}`}>C</span>
                  <div>
                    <strong>Critic: {label(critique.status)}</strong> · {critique.word_count} words · {values.revision_count ?? 0} revision(s) used
                    {critique.notes.length > 0 && <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>{critique.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
                  </div>
                </div>
              )}
              {verdict && (
                <div className="note small" data-testid="compliance">
                  <span className={`note-icon ${verdict.policy_clear ? "badge-good" : "badge-bad"}`}><ShieldIcon width={13} height={13} /></span>
                  <div>
                    <strong>Compliance Guard: {verdict.policy_clear ? "clear" : "blocked"}</strong>
                    <div>{verdict.reason}</div>
                    {(verdict.violations ?? []).length > 0 && <div className="muted">Fixed automatically: {(verdict.violations ?? []).map(label).join(", ")}</div>}
                  </div>
                </div>
              )}
              <div className="tiny muted">Unsupported claims: {values.unsupported_before ?? 0} before verification → {values.unsupported_after ?? 0} after.</div>
            </section>

            {history.length > 0 && (
              <section className="card card-pad stack-sm">
                <h3>Decision history</h3>
                {history.map((h, i) => (
                  <div key={i} className="small">
                    <strong>{label(h.action)}</strong> <span className="muted">{ago(h.ts)}</span>{h.reason ? ` · ${h.reason}` : ""}
                    {h.diff && h.diff.length > 0 && <pre className="preview" style={{ whiteSpace: "pre-wrap", marginTop: 6 }}>{h.diff.join("\n")}</pre>}
                    {(h.promoted_style_rules ?? []).map((r) => <div key={r.key} className="badge badge-accent" style={{ marginTop: 4 }}>Style memory learned: {r.description}</div>)}
                  </div>
                ))}
              </section>
            )}
          </div>

          <aside className="stack sticky">
            <section className="card card-pad stack" data-testid="approval-panel">
              <div className="spread"><h2>Approval</h2><StatusBadge status={snap.status} /></div>
              <dl className="kv">
                <dt>Bid</dt><dd>{money(values.price_quote?.recommended_price)}</dd>
                <dt>Connects</dt><dd>{values.price_quote?.connects_cost ?? 0}</dd>
                {preview?.connects_balance_before !== undefined && <><dt>Balance after</dt><dd>{preview.connects_balance_before} → {preview.connects_balance_after}</dd></>}
                <dt>Risk</dt><dd>{Math.round((values.risk_report?.score ?? 0) * 100)}%</dd>
                <dt>Fit</dt><dd>{Math.round((values.fit_report?.score ?? 0) * 100)}%</dd>
              </dl>
              <p className="tiny muted">{values.price_quote?.rationale}</p>

              {waiting && (
                <details>
                  <summary className="small strong" style={{ cursor: "pointer" }}>Dry-run preview: exactly what will be sent</summary>
                  <div className="preview" style={{ marginTop: 8 }}>
                    {preview?.error ? <span style={{ color: "var(--bad)" }}>{preview.error}</span> : <>
                      <div className="tiny muted">Bid {money(preview?.would_send?.bid_amount)} · {preview?.connects_cost} Connects</div>
                      <div style={{ marginTop: 6, whiteSpace: "pre-wrap" }}>{preview?.would_send?.cover_letter}</div>
                    </>}
                  </div>
                </details>
              )}

              {error && <div className="banner banner-bad small" role="alert">{error}</div>}

              {waiting && mode !== "reject" && (
                <div className="stack-sm">
                  {!interrupt?.can_approve && <div className="banner banner-bad small">Compliance blocked this draft. Edit it or reject it.</div>}
                  <button className="btn btn-good" style={{ width: "100%" }} disabled={busy || !interrupt?.can_approve} onClick={() => decide({ action: "approve" })} data-testid="approve">
                    {busy ? <span className="spinner" /> : "Approve & submit"}
                  </button>
                  <button className="btn btn-danger" style={{ width: "100%" }} disabled={busy} onClick={() => setMode("reject")} data-testid="reject">Reject…</button>
                </div>
              )}
              {waiting && mode === "reject" && (
                <div className="stack-sm">
                  <label className="field"><span>Why are you rejecting it?</span>
                    <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={3} data-testid="reject-reason" placeholder="e.g. Budget too low for the scope" /></label>
                  <div className="row">
                    <button className="btn btn-danger" disabled={busy || !reason.trim()} onClick={() => decide({ action: "reject", reason })} data-testid="confirm-reject">Reject draft</button>
                    <button className="btn btn-ghost" onClick={() => setMode("view")}>Cancel</button>
                  </div>
                </div>
              )}
              {queued && (
                <div className="stack-sm">
                  <div className="banner banner-bad small">Approved, but the marketplace is unavailable. The proposal is queued and will be submitted exactly once.</div>
                  <button className="btn btn-primary" disabled={busy} onClick={retry}>Retry now</button>
                </div>
              )}
              {values.submission && (
                <div className="banner banner-good small" data-testid="submitted">
                  Submitted to the marketplace{values.submission.replayed ? " (replayed, not charged twice)" : ""} · {values.submission.connects_spent} Connects spent.
                </div>
              )}
              {snap.status === "rejected" && <div className="banner banner-warn small">Rejected. Nothing was sent and no Connects were spent.</div>}
              <p className="tiny muted">GigBid never submits, messages or spends Connects without this approval.</p>
            </section>
          </aside>
        </div>
      )}
    </div>
  );
}
