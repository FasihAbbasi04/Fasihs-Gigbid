import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { api, unwrap } from "../lib/api/client";
import { useAuth } from "../lib/auth";
import {
  ActivityIcon, AlertIcon, BoardIcon, ChartIcon, ChatIcon, CheckIcon, GearIcon, InboxIcon, LogoutIcon, MenuIcon,
} from "./Icons";

interface Health { marketplace?: { available: boolean; name: string }; llm?: { enabled: boolean } }

function useHealth(): Health | null {
  const [health, setHealth] = useState<Health | null>(null);
  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const h = (await unwrap(api.GET("/health"))) as Health;
        if (alive) setHealth(h);
      } catch {
        if (alive) setHealth({ marketplace: { available: false, name: "api" } });
      }
    };
    void tick();
    const id = window.setInterval(tick, 5000);
    window.addEventListener("gigbid:marketplace-changed", tick);
    return () => {
      alive = false;
      window.clearInterval(id);
      window.removeEventListener("gigbid:marketplace-changed", tick);
    };
  }, []);
  return health;
}

function usePendingCount(): number {
  const [count, setCount] = useState(0);
  const location = useLocation();
  useEffect(() => {
    api.GET("/approvals").then(({ data }) => setCount(((data as { pending?: unknown[] })?.pending ?? []).length)).catch(() => undefined);
  }, [location.pathname]);
  return count;
}

export function Layout() {
  const { me, logout } = useAuth();
  const health = useHealth();
  const pending = usePendingCount();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  useEffect(() => setOpen(false), [location.pathname]);
  const down = health?.marketplace && !health.marketplace.available;

  const links = [
    { to: "/", label: "Job inbox", icon: <InboxIcon className="nav-icon" />, end: true },
    { to: "/approvals", label: "Approvals", icon: <CheckIcon className="nav-icon" />, count: pending },
    { to: "/pipeline", label: "Pipeline", icon: <BoardIcon className="nav-icon" /> },
    { to: "/messages", label: "Messages", icon: <ChatIcon className="nav-icon" /> },
    { to: "/runs", label: "Agent runs", icon: <ActivityIcon className="nav-icon" /> },
    { to: "/analytics", label: "Analytics", icon: <ChartIcon className="nav-icon" /> },
    { to: "/settings", label: "Settings", icon: <GearIcon className="nav-icon" /> },
  ];

  return (
    <div className="shell">
      {open && <div className="scrim" onClick={() => setOpen(false)} />}
      <nav className={`sidebar ${open ? "open" : ""}`} aria-label="Main">
        <div className="brand"><span className="brand-mark">G</span>GigBid</div>
        {links.map((l) => (
          <NavLink key={l.to} to={l.to} end={l.end} className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            {l.icon}{l.label}{l.count ? <span className="count" aria-label={`${l.count} pending`}>{l.count}</span> : null}
          </NavLink>
        ))}
        <div className="sidebar-foot">
          <div className="strong" style={{ color: "var(--text)" }}>{me?.user.display_name}</div>
          <div className="tiny">
            Marketplace: {health?.marketplace?.available ? "connected" : "unavailable"} · LLM: {health?.llm?.enabled ? "on" : "rules"}
          </div>
          <button className="btn btn-ghost btn-sm" style={{ marginTop: 8, paddingLeft: 0 }} onClick={logout}>
            <LogoutIcon /> Sign out
          </button>
        </div>
      </nav>
      <div className="main">
        <div className="topbar">
          <button className="icon-btn" aria-label="Open menu" onClick={() => setOpen(true)}><MenuIcon /></button>
          <div className="brand" style={{ padding: 0 }}><span className="brand-mark">G</span>GigBid</div>
        </div>
        {down && (
          <div className="banner banner-bad global-banner" role="alert" data-testid="degraded-banner">
            <AlertIcon />
            <div>
              <strong>Marketplace unavailable.</strong>{" "}
              <span className="small">Reading jobs and sending are paused. Approved work is queued and will resume when it is back.</span>
            </div>
          </div>
        )}
        <Outlet />
      </div>
    </div>
  );
}
