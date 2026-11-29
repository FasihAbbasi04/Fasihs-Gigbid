import { label } from "../lib/format";
import type { TraceRow } from "../lib/types";

const NODE_TITLES: Record<string, string> = {
  analyze_job: "Job Analyst", assess_risk: "Risk Assessor", match_fit: "Fit Matcher", decide: "Decision",
  price: "Pricing Strategist", write: "Proposal Writer", verify: "Claim verification", critic: "Critic",
  revise: "Revision requested", compliance: "Compliance Guard", approval: "Human approval", submit: "Submit to marketplace",
  finalize: "Finalize", needs_attention: "Needs attention", classify: "Classify intent", draft: "Draft reply", send: "Send message",
};
const PARALLEL = new Set(["analyze_job", "assess_risk", "match_fit"]);

export interface LiveStep { node: string; label: string; elapsed_s?: number; state: "done" | "wait" | "err" | "run" }

/** Node-by-node progress, either live from the SSE stream or rebuilt from the stored trace. */
export function RunTimeline({ steps }: { steps: LiveStep[] }) {
  return (
    <ol className="timeline" data-testid="timeline">
      {steps.map((s, i) => (
        <li key={`${s.node}-${i}`}>
          <span className={`tl-dot ${s.state === "done" ? "" : s.state}`}>
            {s.state === "done" ? "✓" : s.state === "wait" ? "‖" : s.state === "err" ? "!" : <span className="spinner" style={{ width: 10, height: 10 }} />}
          </span>
          <div className="strong small">
            {NODE_TITLES[s.node] ?? label(s.node)}
            {PARALLEL.has(s.node) && <span className="parallel-tag">parallel</span>}
          </div>
          <div className="tiny muted">{s.label}{s.elapsed_s !== undefined ? ` · ${s.elapsed_s.toFixed(2)}s` : ""}</div>
        </li>
      ))}
    </ol>
  );
}

export function stepsFromTrace(trace: TraceRow[]): LiveStep[] {
  const steps: LiveStep[] = [];
  for (const row of trace) {
    if (row.node === "graph") continue;
    if (row.event === "end") steps.push({ node: row.node, label: `${Math.round(row.duration_ms ?? 0)} ms${row.tokens ? ` · ${row.tokens} tokens` : ""}`, state: "done" });
    if (row.event === "waiting_for_human") steps.push({ node: row.node, label: "Paused for your decision", state: "wait" });
    if (row.event === "error") steps.push({ node: row.node, label: String((row.data as { error?: string })?.error ?? "error"), state: "err" });
  }
  return steps;
}

export { NODE_TITLES };
