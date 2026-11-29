import { Link } from "react-router-dom";
import { api, unwrap } from "../lib/api/client";
import { ago, money } from "../lib/format";
import { useLoad } from "../lib/hooks";
import type { Interrupt, RunRow } from "../lib/types";
import { Empty, ErrorState, Loading, StatusBadge } from "../components/ui";

export function ApprovalsPage() {
  const pending = useLoad(async () => (await unwrap(api.GET("/approvals"))) as unknown as { pending: (RunRow & { interrupt: Interrupt })[] }, [], 10000);
  return (
    <div className="page">
      <div className="page-head"><div><h1>Approvals</h1><p>Everything waiting for your decision. Pending items survive refreshes and server restarts.</p></div></div>
      <div className="card">
        {pending.loading && !pending.data ? <div className="card-pad"><Loading /></div>
          : pending.error ? <div className="card-pad"><ErrorState error={pending.error} onRetry={pending.reload} /></div>
          : !pending.data?.pending.length ? <Empty title="Nothing to approve">Run the bid workflow on a job, or draft a reply to a client message.</Empty>
          : pending.data.pending.map((p) => {
            const isMsg = p.kind === "conversation";
            const to = isMsg ? "/messages" : `/studio/${p.thread_id}`;
            return (
              <Link key={p.thread_id} to={to} className="job-row" data-testid="approval-row">
                <div>
                  <div className="row"><span className="strong">{p.title}</span><StatusBadge status={p.status} /><span className="badge">{isMsg ? "message" : "proposal"}</span></div>
                  <div className="job-meta">
                    {!isMsg && <span>Bid {money(p.interrupt?.price_quote?.recommended_price)}</span>}
                    {!isMsg && <span>{p.interrupt?.price_quote?.connects_cost ?? 0} Connects</span>}
                    {isMsg && <span>Intent: {p.interrupt?.intent}</span>}
                    <span>{ago(p.updated_at)}</span>
                  </div>
                </div>
                <span className="btn btn-sm">Review</span>
              </Link>
            );
          })}
      </div>
    </div>
  );
}
