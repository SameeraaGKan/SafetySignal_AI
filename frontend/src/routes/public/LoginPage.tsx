import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { useAuth } from "../../lib/auth-context";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const user = await login(email, password);
      if (user.role === "reviewer" || user.role === "admin") {
        navigate("/reviewer");
      } else {
        navigate("/");
      }
    } catch {
      setError("Invalid email or password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-sm rounded-3xl border border-white/60 bg-white/60 p-8 shadow-xl backdrop-blur-xl sm:p-10">
      <h1 className="text-2xl font-bold text-slate-900">Log in</h1>
      <form onSubmit={handleSubmit} className="mt-6 flex flex-col gap-4">
        <input
          type="email"
          placeholder="Email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white/80 px-3.5 py-2.5 text-sm focus:border-brand-baltic focus:outline-none focus:ring-2 focus:ring-brand-baltic/30"
          required
        />
        <input
          type="password"
          placeholder="Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white/80 px-3.5 py-2.5 text-sm focus:border-brand-baltic focus:outline-none focus:ring-2 focus:ring-brand-baltic/30"
          required
        />
        {error && <p className="text-sm text-red-600">{error}</p>}
        <button
          type="submit"
          disabled={submitting}
          className="rounded-lg bg-brand-baltic px-4 py-2.5 text-sm font-semibold text-white shadow-lg shadow-brand-baltic/20 transition hover:-translate-y-0.5 hover:bg-brand-baltic-dark disabled:pointer-events-none disabled:opacity-50"
        >
          {submitting ? "Logging in..." : "Log in"}
        </button>
      </form>
      <p className="mt-5 text-sm text-slate-500">
        No account?{" "}
        <Link to="/register" className="font-medium text-brand-baltic hover:underline">
          Register
        </Link>
      </p>
    </div>
  );
}
