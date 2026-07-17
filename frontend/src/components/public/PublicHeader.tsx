import { Link } from "react-router-dom";

import { useAuth } from "../../lib/auth-context";

export function PublicHeader() {
  const { user, logout } = useAuth();
  const isReviewer = user?.role === "reviewer" || user?.role === "admin";

  return (
    <header className="sticky top-0 z-20 border-b border-white/40 bg-white/60 backdrop-blur-xl">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-3.5">
        <Link to="/" className="flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-baltic text-sm font-bold text-white">
            S
          </span>
          <span className="text-sm font-semibold text-slate-900">SafeSignal AI</span>
        </Link>

        <div className="flex items-center gap-4 text-sm">
          {isReviewer ? (
            <Link
              to="/reviewer"
              className="rounded-md bg-brand-baltic px-3.5 py-1.5 font-medium text-white hover:bg-brand-baltic-dark"
            >
              Reviewer dashboard
            </Link>
          ) : user ? (
            <>
              <span className="text-slate-500">{user.name}</span>
              <button onClick={logout} className="font-medium text-brand-baltic hover:underline">
                Log out
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="font-medium text-slate-600 hover:text-brand-baltic">
                Log in
              </Link>
              <Link
                to="/register"
                className="rounded-md bg-brand-baltic px-3.5 py-1.5 font-medium text-white hover:bg-brand-baltic-dark"
              >
                Register
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
