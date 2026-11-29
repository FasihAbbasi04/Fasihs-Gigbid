import { useState } from "react";
import { evidenceId, label } from "../lib/format";
import type { ClaimCheck, Evidence } from "../lib/types";

function EvidenceCard({ item }: { item: Evidence }) {
  return (
    <>
      <div className="strong">{item.title}</div>
      <div className="tiny muted" style={{ margin: "2px 0 6px" }}>
        {evidenceId(item)} · {label(item.type)} {item.outcome ? `· ${item.outcome}` : ""}
      </div>
      <div>{item.summary ?? item.description}</div>
      {item.skills && item.skills.length > 0 && (
        <div className="chips" style={{ marginTop: 8 }}>{item.skills.map((s) => <span key={s} className="chip">{s}</span>)}</div>
      )}
    </>
  );
}

/** An inline [evidence-id] citation that shows the evidence on hover or keyboard focus. */
export function Cite({ id, index, hover = true }: { id: string; index: Record<string, Evidence>; hover?: boolean }) {
  const [open, setOpen] = useState(false);
  const item = index[id];
  return (
    <button
      type="button"
      className="cite"
      onMouseEnter={() => hover && setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
      aria-label={`Evidence ${id}`}
    >
      {id}
      {open && (
        <span className="hovercard" role="tooltip">
          {item ? <EvidenceCard item={item} /> : <span className="muted">Evidence {id} is not in your portfolio any more.</span>}
        </span>
      )}
    </button>
  );
}

const CITE_RE = /\[([\w-]+)\]/g;

/** Renders one claim sentence, coloured by verification status, with hoverable citations. */
export function ClaimSpan({ claim, index }: { claim: ClaimCheck; index: Record<string, Evidence> }) {
  const [open, setOpen] = useState(false);
  const parts: (string | { id: string })[] = [];
  let last = 0;
  for (const m of claim.claim.matchAll(CITE_RE)) {
    parts.push(claim.claim.slice(last, m.index));
    parts.push({ id: m[1] });
    last = (m.index ?? 0) + m[0].length;
  }
  parts.push(claim.claim.slice(last));
  const verifiable = claim.status !== "not_verifiable";
  const support = (claim.evidence_ids ?? []).map((id) => index[id]).filter(Boolean);
  return (
    <span
      className={verifiable ? `claim claim-${claim.status}` : undefined}
      onMouseEnter={() => verifiable && setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      data-status={claim.status}
    >
      {parts.map((p, i) => (typeof p === "string" ? <span key={i}>{p}</span> : <Cite key={i} id={p.id} index={index} hover={!verifiable} />))}
      {open && (
        <span className="hovercard" role="tooltip">
          <div className="strong" style={{ marginBottom: 4 }}>{label(claim.status)}</div>
          {support.length ? support.map((e) => <div key={evidenceId(e)} style={{ marginTop: 6 }}><EvidenceCard item={e} /></div>)
            : <div className="muted">No portfolio evidence supports this sentence.</div>}
        </span>
      )}{" "}
    </span>
  );
}
