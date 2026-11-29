import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, unwrap } from "../lib/api/client";
import { useAuth } from "../lib/auth";
import { useLoad } from "../lib/hooks";
import { ErrorState, Loading } from "../components/ui";

interface Persona { freelancer_id: string; display_name: string; headline: string; skills: string[]; hourly_rate_usd: number }

const STEPS = ["Persona", "Rates & budget", "Portfolio", "Marketplace"];

export function OnboardingPage() {
  const nav = useNavigate();
  const { refresh } = useAuth();
  const [step, setStep] = useState(0);
  const settings = useLoad(async () => (await unwrap(api.GET("/settings"))) as unknown as {
    settings: Record<string, unknown>; personas: Persona[];
  });
  const [form, setForm] = useState<Record<string, unknown>>({});
  const [item, setItem] = useState({ title: "", summary: "", skills: "" });
  const [added, setAdded] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  if (settings.loading) return <div className="page"><Loading /></div>;
  if (settings.error || !settings.data) return <div className="page"><ErrorState error={settings.error ?? new Error("No settings")} /></div>;
  const s = { ...settings.data.settings, ...form };
  const set = (k: string, v: unknown) => setForm((f) => ({ ...f, [k]: v }));

  const addItem = async () => {
    setError(null);
    try {
      const res = (await unwrap(api.POST("/portfolio", {
        body: { title: item.title, summary: item.summary, skills: item.skills.split(",").map((x) => x.trim()).filter(Boolean), type: "case_study" },
      }))) as { item: { title: string } };
      setAdded((a) => [...a, res.item.title]);
      setItem({ title: "", summary: "", skills: "" });
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const finish = async () => {
    await unwrap(api.PUT("/settings", { body: { ...form, onboarded: true } as never }));
    await refresh();
    nav("/");
  };

  return (
    <div className="page" style={{ maxWidth: 720 }}>
      <div className="page-head"><div><h1>Set up GigBid</h1><p>Four quick steps. You can change all of this later in Settings.</p></div></div>
      <div className="steps" aria-label={`Step ${step + 1} of ${STEPS.length}`}>
        {STEPS.map((name, i) => <div key={name} className={`step ${i <= step ? "done" : ""}`} title={name} />)}
      </div>
      <div className="card card-pad stack">
        <h2>{step + 1}. {STEPS[step]}</h2>

        {step === 0 && (
          <div className="grid grid-2">
            {settings.data.personas.map((p) => (
              <button key={p.freelancer_id} type="button" className="persona-card" aria-pressed={s.persona_id === p.freelancer_id}
                onClick={() => set("persona_id", p.freelancer_id)}>
                <div className="strong">{p.display_name}</div>
                <div className="small muted">{p.headline} · ${p.hourly_rate_usd}/h</div>
                <div className="chips" style={{ marginTop: 8 }}>{p.skills.map((sk) => <span className="chip" key={sk}>{sk}</span>)}</div>
              </button>
            ))}
          </div>
        )}

        {step === 1 && (
          <div className="grid grid-2">
            <label className="field"><span>Hourly rate floor (USD)</span>
              <input type="number" min={0} value={Number(s.hourly_rate_floor ?? 25)} onChange={(e) => set("hourly_rate_floor", Number(e.target.value))} /></label>
            <label className="field"><span>Minimum project budget (USD)</span>
              <input type="number" min={0} value={Number(s.minimum_project_budget ?? 150)} onChange={(e) => set("minimum_project_budget", Number(e.target.value))} /></label>
            <label className="field"><span>Weekly Connects budget</span>
              <input type="number" min={0} value={Number(s.weekly_connects_budget ?? 60)} onChange={(e) => set("weekly_connects_budget", Number(e.target.value))} />
              <small>Approvals that would exceed this are refused.</small></label>
            <label className="field"><span>Autonomy</span>
              <select value={String(s.autonomy ?? "suggest")} onChange={(e) => set("autonomy", e.target.value)}>
                <option value="suggest">Suggest only</option>
                <option value="auto_skip_low_fit">Auto-skip low-fit jobs</option>
              </select>
              <small>GigBid never sends anything without your approval.</small></label>
          </div>
        )}

        {step === 2 && (
          <div className="stack">
            <p className="small muted">Your persona's case studies are already loaded. Add your own work and it is indexed immediately.</p>
            <label className="field"><span>Project title</span><input type="text" value={item.title} onChange={(e) => setItem({ ...item, title: e.target.value })} /></label>
            <label className="field"><span>What you did</span><textarea value={item.summary} onChange={(e) => setItem({ ...item, summary: e.target.value })} /></label>
            <label className="field"><span>Skills (comma separated)</span><input type="text" value={item.skills} onChange={(e) => setItem({ ...item, skills: e.target.value })} /></label>
            {error && <div className="banner banner-bad small">{error}</div>}
            <div className="row">
              <button className="btn" type="button" onClick={addItem} disabled={item.title.length < 3 || item.summary.length < 10}>Add to portfolio</button>
              {added.map((t) => <span key={t} className="badge badge-good">Added: {t}</span>)}
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="grid grid-2">
            <div className="card card-pad">
              <div className="spread"><h3>GigSim</h3><span className="badge badge-good">Connected</span></div>
              <p className="small muted" style={{ marginTop: 6 }}>The course marketplace simulator. All grading runs here.</p>
            </div>
            <div className="card card-pad">
              <div className="spread"><h3>Upwork (live)</h3><span className="badge">Not connected</span></div>
              <p className="small muted" style={{ marginTop: 6 }}>Connects through Upwork's official MCP server with OAuth. Set MARKETPLACE_MODE=upwork_live on the server to enable.</p>
            </div>
          </div>
        )}

        <div className="spread">
          <button className="btn" type="button" disabled={step === 0} onClick={() => setStep(step - 1)}>Back</button>
          {step < STEPS.length - 1
            ? <button className="btn btn-primary" type="button" onClick={() => setStep(step + 1)}>Continue</button>
            : <button className="btn btn-primary" type="button" onClick={finish}>Finish setup</button>}
        </div>
      </div>
    </div>
  );
}
