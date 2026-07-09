import { Link, NavLink, Outlet } from "react-router-dom";

import { useAuth } from "../../lib/auth-context";

const QUEUES = [
  { key: "new", label: "New Reports" },
  { key: "serious_urgent", label: "Serious / Urgent" },
  { key: "missing_info", label: "Missing Info" },
  { key: "ready_for_review", label: "Ready for Review" },
  { key: "duplicate_check", label: "Duplicate Check" },
];

export function DashboardLayout() {
  const { user, logout } = useAuth();

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-3">
        <Link to="/reviewer" className="text-lg font-bold text-slate-900">
          SafeSignal AI — PV Review
        </Link>
        <div className="flex items-center gap-4 text-sm text-slate-600">
          <span>{user?.name}</span>
          <button onClick={logout} className="text-blue-700 underline">
            Log out
          </button>
        </div>
      </header>
      <div className="flex">
        <nav className="w-56 shrink-0 border-r border-slate-200 bg-white p-4">
          <ul className="flex flex-col gap-1">
            {QUEUES.map((q) => (
              <li key={q.key}>
                <NavLink
                  to={`/reviewer?queue=${q.key}`}
                  className="block rounded-md px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
                >
                  {q.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
