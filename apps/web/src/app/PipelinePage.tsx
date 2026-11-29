import { useState } from "react";
import { Link } from "react-router-dom";
import { api, unwrap } from "../lib/api/client";
import { ago, label, money } from "../lib/format";
import { useLoad } from "../lib/hooks";
import { ErrorState, Loading } from "../components/ui";

interface Card { job_id: string; title: string; thread_id: string; summary: Record<string, unknown>; updated_at: number; connects_spent?: number; status: string }
const NEXT = ["viewed", "replied", "interview", "hired", "lost", "ignored"] as const;

export function PipelinePage() {
  const board = useLoad(async () => (await unwrap(api.GET("/pipeline"))) as unknown as { columns: string[]; cards: Record<string, Card[]> }, [], 15000);
  const [note, setNote] = useState<string | null>(null);

  const move = async (jobId: string, status: (typeof NEXT)[number]) => {
    const res = (await unwrap(api.POST("/pipeline/{job_id}/status", { params: { path: { job_id: jobId } }, body: { status } }))) as unknown as { outcome_memory_updated: boolean };
    setNote(res.outcome_memory_updated ? `Moved to ${status}. Outcome memory updated for this job category.` : `Moved to ${status}.`);
    void board.reload();
  };

  return (
    <div className="page" style={{ maxWidth: "none" }}>
      <div className="page-head">
        <div><h1>Pipeline</h1><p>Every proposal from draft to outcome. Cards move when the marketplace reports an event (simulate one from a card's menu).</p></div>
      </div>
      {note && <div className="banner banner-good small" style={{ marginBottom: 14 }} role="status">{note}</div>}
      {board.loading && !board.data ? <Loading rows={3} />
        : board.error ? <ErrorState error={board.error} onRetry={board.reload} />
        : (
          <div className="kanban" data-testid="kanban">
            {board.data!.columns.map((col) => {
              const cards = board.data!.cards[col] ?? [];
              return (
                <section key={col} className="kcol" aria-label={col}>
                  <h3>{label(col)} <span>{cards.length}</span></h3>
                  {cards.map((c) => (
                    <article key={c.job_id} className="kcard">
                      <Link to={col === "drafted" ? `/studio/${c.thread_id}` : `/runs/${c.thread_id}`} className="strong" style={{ color: "var(--text)" }}>{c.title}</Link>
                      <div className="tiny muted" style={{ marginTop: 4 }}>
                        {money(c.summary.price as number)} · {c.connects_spent ?? c.summary.connects as number ?? 0} Connects · {ago(c.updated_at)}
                      </div>
                      {col !== "drafted" && (
                        <label className="tiny" style={{ display: "block", marginTop: 8 }}>
                          <span className="sr-only">Simulate marketplace event</span>
                          <select value="" onChange={(e) => e.target.value && move(c.job_id, e.target.value as (typeof NEXT)[number])} style={{ padding: "4px 6px", fontSize: "0.78rem" }}>
                            <option value="">Simulate event…</option>
                            {NEXT.map((n) => <option key={n} value={n}>{label(n)}</option>)}
                          </select>
                        </label>
                      )}
                    </article>
                  ))}
                  {cards.length === 0 && <p className="tiny muted" style={{ padding: "0 6px" }}>Empty</p>}
                </section>
              );
            })}
          </div>
        )}
    </div>
  );
}
