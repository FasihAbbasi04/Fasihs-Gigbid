import { useState } from "react";
import { api, unwrap } from "../lib/api/client";
import { evidenceId, label } from "../lib/format";
import { useLoad } from "../lib/hooks";
import type { Evidence } from "../lib/types";
import { ErrorState, Loading } from "../components/ui";

interface SettingsData {
  settings: Record<string, unknown> & { saved_searches?: { query: string; every_hours: number }[] };
  personas: { freelancer_id: string; display_name: string; headline: string }[];
}
interface MemoryData {
  style: { key: string; description: string; evidence_count: number }[];
  style_candidates: { key: string; description: string; count: number }[];
  outcome: { key: string; category: string; total: number; counts: Record<string, number> }[];
}

export function SettingsPage() {
  const s = useLoad(async () => (await unwrap(api.GET("/settings"))) as unknown as SettingsData);
  const mem = useLoad(async () => (await unwrap(api.GET("/memory"))) as unknown as MemoryData);
  const portfolio = useLoad(async () => (await unwrap(api.GET("/portfolio"))) as unknown as { items: Evidence[] });
  const market = useLoad(async () => (await unwrap(api.GET("/admin/marketplace"))) as unknown as { available: boolean; name: string; connects: { balance: number } | null });
  const [form, setForm] = useState<Record<string, unknown>>({});
  const [saved, setSaved] = useState<string | null>(null);
  const [search, setSearch] = useState("");

  if (s.loading && !s.data) return <div className="page"><Loading rows={5} /></div>;
  if (s.error || !s.data) return <div className="page"><ErrorState error={s.error ?? new Error("No settings")} /></div>;
  const cur = { ...s.data.settings, ...form };
  const set = (k: string, v: unknown) => setForm((f) => ({ ...f, [k]: v }));
  const searches = (cur.saved_searches as { query: string; every_hours: number }[]) ?? [];

  const save = async () => {
    await unwrap(api.PUT("/settings", { body: form as never }));
    setSaved("Settings saved.");
    setForm({});
    await s.reload();
  };
  const forget = async (kind: string, key: string) => {
    await unwrap(api.DELETE("/memory/{kind}/{key}", { params: { path: { kind, key } } }));
    await mem.reload();
  };
  const toggleMarket = async (available: boolean) => {
    await unwrap(api.POST("/admin/marketplace", { body: { available } }));
    window.dispatchEvent(new Event("gigbid:marketplace-changed"));
    await market.reload();
  };
  const removeItem = async (id: string) => {
    await unwrap(api.DELETE("/portfolio/{evidence_id}", { params: { path: { evidence_id: id } } }));
    await portfolio.reload();
  };

  return (
    <div className="page">
      <div className="page-head"><div><h1>Settings</h1><p>Autonomy, budgets, saved searches, connected accounts and what GigBid has learned.</p></div></div>
      <div className="grid grid-2">
        <section className="card card-pad stack">
          <h2>Profile and autonomy</h2>
          <label className="field"><span>Persona</span>
            <select value={String(cur.persona_id)} onChange={(e) => set("persona_id", e.target.value)}>
              {s.data.personas.map((p) => <option key={p.freelancer_id} value={p.freelancer_id}>{p.display_name} · {p.headline}</option>)}
            </select></label>
          <label className="field"><span>Autonomy</span>
            <select value={String(cur.autonomy)} onChange={(e) => set("autonomy", e.target.value)}>
              <option value="suggest">Suggest only</option>
              <option value="auto_skip_low_fit">Auto-skip low-fit jobs</option>
            </select><small>Sending is never automatic, at any autonomy level.</small></label>
          <div className="grid grid-2">
            <label className="field"><span>Weekly Connects budget</span>
              <input type="number" min={0} value={Number(cur.weekly_connects_budget)} onChange={(e) => set("weekly_connects_budget", Number(e.target.value))} /></label>
            <label className="field"><span>Hourly rate floor</span>
              <input type="number" min={0} value={Number(cur.hourly_rate_floor)} onChange={(e) => set("hourly_rate_floor", Number(e.target.value))} /></label>
          </div>
          <div>
            <div className="strong small" style={{ marginBottom: 6 }}>Saved searches</div>
            <div className="chips">
              {searches.map((q, i) => (
                <span key={i} className="chip">{q.query} · every {q.every_hours}h{" "}
                  <button className="btn btn-ghost btn-sm" style={{ padding: 0 }} aria-label={`Remove ${q.query}`} onClick={() => set("saved_searches", searches.filter((_, j) => j !== i))}>×</button>
                </span>
              ))}
            </div>
            <div className="row" style={{ marginTop: 8 }}>
              <input type="text" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Add a search, e.g. pandas" style={{ maxWidth: 240 }} />
              <button className="btn btn-sm" disabled={!search.trim()} onClick={() => { set("saved_searches", [...searches, { query: search.trim(), every_hours: 6 }]); setSearch(""); }}>Add</button>
            </div>
          </div>
          <div className="row">
            <button className="btn btn-primary" disabled={Object.keys(form).length === 0} onClick={save}>Save settings</button>
            {saved && <span className="small muted" role="status">{saved}</span>}
          </div>
        </section>

        <section className="card card-pad stack">
          <h2>Connected accounts</h2>
          {market.data && (
            <div className="note">
              <span className={`note-icon ${market.data.available ? "badge-good" : "badge-bad"}`}>{market.data.available ? "✓" : "!"}</span>
              <div style={{ flex: 1 }}>
                <div className="strong small">GigSim marketplace · {market.data.available ? "connected" : "unavailable"}</div>
                <div className="tiny muted">Connects balance: {market.data.connects?.balance ?? "unknown"}</div>
              </div>
              <button className={`btn btn-sm ${market.data.available ? "btn-danger" : ""}`} onClick={() => toggleMarket(!market.data!.available)} data-testid="toggle-marketplace">
                {market.data.available ? "Simulate outage" : "Restore"}
              </button>
            </div>
          )}
          <div className="note">
            <span className="note-icon">U</span>
            <div><div className="strong small">Upwork (live) · not connected</div>
              <div className="tiny muted">Uses Upwork's official MCP server with OAuth 2.1. Every write is a draft you confirm on Upwork.</div></div>
          </div>

          <h2 style={{ marginTop: 8 }}>Memory</h2>
          <p className="small muted">Only promoted knowledge is stored. Style rules need repeated edits before they are learned.</p>
          {mem.data && (
            <div className="stack-sm" data-testid="memory">
              {mem.data.style.length === 0 && <p className="small muted">No style rules learned yet.</p>}
              {mem.data.style.map((m) => (
                <div key={m.key} className="spread small"><span><span className="badge badge-accent">style</span> {m.description} <span className="muted">({m.evidence_count} edits)</span></span>
                  <button className="btn btn-sm btn-danger" onClick={() => forget("style", m.key)}>Forget</button></div>
              ))}
              {mem.data.outcome.map((m) => (
                <div key={m.key} className="spread small"><span><span className="badge badge-info">outcome</span> {label(m.category)}: {Object.entries(m.counts).map(([k, n]) => `${n} ${k}`).join(", ")}</span>
                  <button className="btn btn-sm btn-danger" onClick={() => forget("outcome", m.key)}>Forget</button></div>
              ))}
              {mem.data.style_candidates.filter((c) => !mem.data!.style.some((s2) => s2.key === c.key)).slice(0, 5).map((c) => (
                <div key={c.key} className="small muted">Observed once, not learned yet: {c.description}</div>
              ))}
            </div>
          )}
        </section>

        <section className="card card-pad stack-sm" style={{ gridColumn: "1 / -1" }}>
          <h2>Portfolio evidence</h2>
          {(portfolio.data?.items ?? []).map((e) => (
            <div key={evidenceId(e)} className="spread note">
              <div><div className="strong small">{e.title} <span className="tiny muted mono">{evidenceId(e)}</span></div>
                <div className="tiny muted">{e.summary}</div></div>
              {evidenceId(e).startsWith("user-") && <button className="btn btn-sm btn-danger" onClick={() => removeItem(evidenceId(e))}>Delete</button>}
            </div>
          ))}
        </section>
      </div>
    </div>
  );
}
