import { useState } from "react";
import { api, unwrap } from "../lib/api/client";
import { ago, label } from "../lib/format";
import { useLoad } from "../lib/hooks";
import type { Snapshot } from "../lib/types";
import { Empty, ErrorState, Loading, StatusBadge } from "../components/ui";

interface InboxMessage { message_id?: string; job_id?: string; client_id?: string; body: string; direction?: string; ts?: number }

function ThreadCard({ thread, onChange }: { thread: Snapshot; onChange: () => void }) {
  const [edit, setEdit] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const v = thread.values;
  const waiting = thread.interrupt?.kind === "message_approval";
  const act = async (body: { action: "approve" | "edit" | "reject"; edited_cover_letter?: string; reason?: string }) => {
    setBusy(true);
    setError(null);
    try {
      await unwrap(api.POST("/approvals/{thread_id}", { params: { path: { thread_id: thread.thread_id } }, body }));
      setEdit(null);
      onChange();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const intentTone = v.intent === "suspicious" ? "badge-bad" : v.intent === "interview_request" ? "badge-good" : "badge-info";
  return (
    <article className="card card-pad stack-sm" data-testid="thread">
      <div className="spread">
        <span className={`badge ${intentTone}`}>{label(v.intent)}</span>
        <StatusBadge status={thread.status} />
      </div>
      <div className="bubble bubble-in">{v.message}</div>
      {edit !== null ? (
        <div className="stack-sm">
          <textarea value={edit} onChange={(e) => setEdit(e.target.value)} rows={4} aria-label="Edit reply" />
          <div className="row"><button className="btn btn-primary btn-sm" disabled={busy} onClick={() => act({ action: "edit", edited_cover_letter: edit })}>Save edit</button>
            <button className="btn btn-ghost btn-sm" onClick={() => setEdit(null)}>Cancel</button></div>
        </div>
      ) : (
        <div className="bubble bubble-out">{v.draft_response}</div>
      )}
      {(v.interview_slots ?? []).length > 0 && (
        <div className="chips" aria-label="Suggested interview slots">
          {v.interview_slots!.flatMap((d) => d.slots.map((s) => <span key={`${d.day}${s}`} className="chip chip-good">{d.day} {s}</span>))}
        </div>
      )}
      {error && <div className="banner banner-bad small">{error}</div>}
      {waiting && edit === null && (
        <div className="row">
          <button className="btn btn-good btn-sm" disabled={busy} onClick={() => act({ action: "approve" })}>Approve &amp; send</button>
          <button className="btn btn-sm" disabled={busy} onClick={() => setEdit(v.draft_response ?? "")}>Edit</button>
          <button className="btn btn-danger btn-sm" disabled={busy} onClick={() => act({ action: "reject", reason: "Not sending" })}>Reject</button>
        </div>
      )}
      {thread.interrupt?.kind === "marketplace_unavailable" && <div className="banner banner-bad small">Queued: the marketplace is unavailable.</div>}
    </article>
  );
}

export function MessagesPage() {
  const data = useLoad(async () => (await unwrap(api.GET("/messages"))) as unknown as { inbox: InboxMessage[]; threads: Snapshot[] });
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const draft = async (message: string, jobId?: string) => {
    setBusy(true);
    setError(null);
    try {
      await unwrap(api.POST("/runs/conversation", { body: { message, job_id: jobId ?? null } }));
      setText("");
      await data.reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const incoming = (data.data?.inbox ?? []).filter((m) => m.direction !== "outgoing");
  return (
    <div className="page">
      <div className="page-head"><div><h1>Messages</h1><p>Client replies with a suggested response. Nothing is sent until you approve it.</p></div></div>
      {data.loading && !data.data ? <Loading /> : data.error ? <ErrorState error={data.error} onRetry={data.reload} /> : (
        <div className="split">
          <div className="stack">
            {(data.data?.threads ?? []).length === 0
              ? <div className="card"><Empty title="No drafted replies yet">Pick a client message on the right, or paste one.</Empty></div>
              : data.data!.threads.map((t) => <ThreadCard key={t.thread_id} thread={t} onChange={data.reload} />)}
          </div>
          <aside className="stack">
            <section className="card">
              <div className="card-head"><h2>Client inbox</h2></div>
              {incoming.length === 0 ? <Empty title="No client messages" /> : incoming.map((m, i) => (
                <div key={m.message_id ?? i} className="job-row" style={{ gridTemplateColumns: "1fr auto" }}>
                  <div>
                    <div className="tiny muted">{m.client_id} · {m.job_id} {m.ts ? `· ${ago(m.ts)}` : ""}</div>
                    <div className="small" style={{ marginTop: 4 }}>{m.body}</div>
                  </div>
                  <button className="btn btn-sm" disabled={busy} onClick={() => draft(m.body, m.job_id)}>Draft reply</button>
                </div>
              ))}
            </section>
            <section className="card card-pad stack-sm">
              <label className="field"><span>Paste a client message</span>
                <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} placeholder="e.g. Can we hop on a call this week?" /></label>
              {error && <div className="banner banner-bad small">{error}</div>}
              <button className="btn btn-primary" disabled={busy || !text.trim()} onClick={() => draft(text)}>{busy ? <span className="spinner" /> : "Draft reply"}</button>
            </section>
          </aside>
        </div>
      )}
    </div>
  );
}
