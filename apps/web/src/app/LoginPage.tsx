import { useState, type FormEvent } from "react";
import { useAuth } from "../lib/auth";

export function LoginPage() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "login") await login(username, password);
      else await register(username, password);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-wrap">
      <section className="auth-hero">
        <div className="brand" style={{ padding: 0, color: "#fff" }}>
          <span className="brand-mark" style={{ background: "rgba(255,255,255,.2)" }}>G</span>GigBid
        </div>
        <div>
          <h1>Bid on the right jobs, with proposals you can prove.</h1>
          <ul style={{ paddingLeft: 18, marginTop: 20, opacity: 0.92 }}>
            <li>Scam, free-work and injected-instruction posts are flagged before you spend Connects.</li>
            <li>Every claim in a draft links to real portfolio evidence.</li>
            <li>Nothing is sent until you approve it.</li>
          </ul>
        </div>
        <p className="small" style={{ opacity: 0.75 }}>Demo build · synthetic GigSim marketplace data</p>
      </section>
      <section className="auth-form">
        <form className="card card-pad stack" onSubmit={submit} aria-labelledby="auth-title">
          <div>
            <h2 id="auth-title">{mode === "login" ? "Sign in" : "Create an account"}</h2>
            <p className="small muted" style={{ marginTop: 4 }}>
              {mode === "login" ? "Use the reviewer login from the submission, or your own account." : "You will pick a persona and set budgets next."}
            </p>
          </div>
          <label className="field">
            <span>Username</span>
            <input type="text" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required />
          </label>
          <label className="field">
            <span>Password</span>
            <input type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} value={password}
              onChange={(e) => setPassword(e.target.value)} required minLength={mode === "register" ? 8 : 1} />
            {mode === "register" && <small>At least 8 characters.</small>}
          </label>
          {error && <div className="banner banner-bad small" role="alert">{error}</div>}
          <button className="btn btn-primary" type="submit" disabled={busy} style={{ width: "100%" }}>
            {busy ? <span className="spinner" /> : mode === "login" ? "Sign in" : "Create account"}
          </button>
          <p className="small muted" style={{ textAlign: "center" }}>
            {mode === "login" ? "New here? " : "Have an account? "}
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setMode(mode === "login" ? "register" : "login")}>
              {mode === "login" ? "Create an account" : "Sign in"}
            </button>
          </p>
        </form>
      </section>
    </div>
  );
}
