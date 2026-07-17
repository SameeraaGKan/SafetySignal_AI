import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../../lib/auth-context";
import { QUEUE_THEME } from "../../lib/queueTheme";

export function DashboardLayout() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const activeQueue =
    location.pathname === "/reviewer/queue" ? new URLSearchParams(location.search).get("queue") : null;
  const isOverviewActive = location.pathname === "/reviewer";

  const initials = (user?.name ?? "?")
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  return (
    <div className="flex min-h-screen bg-[#f9f9f7]">
      <aside className="flex w-64 shrink-0 flex-col bg-gradient-to-b from-brand-midnight to-brand-coffee px-4 py-6 text-[#c3c2b7]">
        <Link to="/reviewer" className="mb-8 flex items-center gap-2 px-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-baltic text-sm font-bold text-white">
            S
          </span>
          <span className="leading-tight">
            <span className="block text-sm font-semibold text-white">SafeSignal AI</span>
            <span className="block text-xs text-[#898781]">PV Review</span>
          </span>
        </Link>

        <nav className="flex flex-1 flex-col gap-1">
          <button
            onClick={() => navigate("/reviewer")}
            className={`flex items-center gap-3 rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors ${
              isOverviewActive ? "bg-brand-icy/15 text-white" : "hover:bg-white/5 hover:text-white"
            }`}
          >
            <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth={1.6} className="h-5 w-5 shrink-0">
              <path d="M3 10.5 10 4l7 6.5M4.5 10v6.5h11V10" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            Overview
          </button>

          <div className="my-3 border-t border-white/10" />
          <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wide text-[#6f6e69]">Queues</p>

          {QUEUE_THEME.map((q) => {
            const active = activeQueue === q.key;
            return (
              <button
                key={q.key}
                onClick={() => navigate(`/reviewer/queue?queue=${q.key}`)}
                className={`flex items-center gap-3 rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors ${
                  active ? "bg-brand-icy/15 text-white" : "hover:bg-white/5 hover:text-white"
                }`}
              >
                <span style={{ color: q.accent }} className="shrink-0">
                  {q.icon}
                </span>
                {q.label}
              </button>
            );
          })}
        </nav>

        <div className="mt-6 flex items-center gap-3 rounded-lg bg-white/5 px-3 py-2.5">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-baltic text-xs font-semibold text-white">
            {initials}
          </span>
          <span className="min-w-0 flex-1 leading-tight">
            <span className="block truncate text-sm font-medium text-white">{user?.name}</span>
            <span className="block text-xs capitalize text-[#898781]">{user?.role}</span>
          </span>
          <button onClick={logout} title="Log out" className="shrink-0 text-[#898781] hover:text-white">
            <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth={1.6} className="h-4 w-4">
              <path d="M7.5 3.5H4v13h3.5M13 6.5 16.5 10 13 13.5M16.5 10H7.5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        </div>
      </aside>

      <div className="flex-1">
        <header className="flex items-center justify-between border-b border-[rgba(11,11,11,0.1)] bg-white px-8 py-4">
          <div>
            <p className="text-xs text-[#898781]">Pharmacovigilance</p>
            <h1 className="text-base font-semibold text-[#0b0b0b]">Reviewer Dashboard</h1>
          </div>
        </header>
        <main className="p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
