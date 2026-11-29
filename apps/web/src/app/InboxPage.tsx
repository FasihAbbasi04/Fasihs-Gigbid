import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, unwrap } from "../lib/api/client";
import { label, money } from "../lib/format";
import { useLoad } from "../lib/hooks";
import type { InboxJob } from "../lib/types";
import { DecisionBadge, Empty, ErrorState, Loading, RiskBadge, ScoreRing, StatusBadge } from "../components/ui";

type Filter = "all" | "bid" | "watch" | "skip";

export function InboxPage() {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const inbox = useLoad(async () => (await unwrap(api.GET("/jobs/inbox", { params: { query: { q: "" } } }))) as unknown as { jobs: InboxJob[] }, [], 15000);

  const jobs = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (inbox.data?.jobs ?? []).filter((j) =>
      (filter === "all" || j.decision === filter) &&
      (!q || `${j.title} ${j.required_skills.join(" ")}`.toLowerCase().includes(q)));
  }, [inbox.data, query, filter]);
  const counts = useMemo(() => {
    const c: Record<string, number> = { all: 0, bid: 0, watch: 0, skip: 0 };
    for (const j of inbox.data?.jobs ?? []) { c.all += 1; c[j.decision] += 1; }
    return c;
  }, [inbox.data]);

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Job inbox</h1>
          <p>New jobs from your saved searches, ranked by fit. Risky posts are flagged before you spend Connects.</p>
        </div>
      </div>
      <div className="card">
        <div className="card-head">
          <div className="toolbar">
            <label className="sr-only" htmlFor="job-search">Search jobs</label>
            <input id="job-search" type="text" placeholder="Search title or skill…" value={query} onChange={(e) => setQuery(e.target.value)} />
            <div className="seg" role="group" aria-label="Filter by recommendation">
              {(["all", "bid", "watch", "skip"] as Filter[]).map((f) => (
                <button key={f} type="button" aria-pressed={filter === f} onClick={() => setFilter(f)}>
                  {f === "all" ? "All" : f[0].toUpperCase() + f.slice(1)} ({counts[f] ?? 0})
                </button>
              ))}
            </div>
          </div>
        </div>
        {inbox.loading && !inbox.data ? <div className="card-pad"><Loading rows={4} /></div>
          : inbox.error ? <div className="card-pad"><ErrorState error={inbox.error} onRetry={inbox.reload} /></div>
          : jobs.length === 0 ? <Empty title="No jobs match">Try clearing the search or the filter.</Empty>
          : jobs.map((job) => (
            <Link key={job.job_id} to={`/jobs/${job.job_id}`} className={`job-row ${job.auto_skipped ? "dim" : ""}`} data-testid="job-row">
              <div>
                <div className="row" style={{ gap: 8 }}>
                  <span className="strong">{job.title}</span>
                  <DecisionBadge decision={job.decision} />
                  {job.auto_skipped && <span className="badge">auto-skipped</span>}
                  {job.run && <StatusBadge status={job.run.status} />}
                </div>
                <div className="job-meta">
                  <span>{money(job.budget?.min)}–{money(job.budget?.max)}</span>
                  <span>Suggested {money(job.price)}</span>
                  <span>{job.connects_cost} Connects</span>
                  <span>{label(job.category)}</span>
                </div>
                <div className="row" style={{ marginTop: 8, gap: 6 }}>
                  <RiskBadge score={job.risk.score} flags={job.risk.flags} />
                  {job.risk.flags.slice(0, 3).map((f) => <span key={f} className="chip chip-warn">{label(f)}</span>)}
                  {job.required_skills.slice(0, 4).map((s) => <span key={s} className="chip">{s}</span>)}
                </div>
              </div>
              <ScoreRing value={job.fit_score} label="Fit" />
            </Link>
          ))}
      </div>
    </div>
  );
}
