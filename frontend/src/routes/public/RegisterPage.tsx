import { useState } from "react";
import { useNavigate } from "react-router-dom";

import * as authApi from "../../api/auth";
import { useAuth } from "../../lib/auth-context";

export function RegisterPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "caregiver" });
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await authApi.register({
        name: form.name,
        email: form.email,
        password: form.password,
        role: form.role as any,
      });
      await login(form.email, form.password);
      navigate("/");
    } catch {
      setError("Could not create your account. The email may already be registered.");
    } finally {
      setSubmitting(false);
    }
  }

  const fieldClass =
    "rounded-lg border border-slate-200 bg-white/80 px-3.5 py-2.5 text-sm focus:border-brand-baltic focus:outline-none focus:ring-2 focus:ring-brand-baltic/30";

  return (
    <div className="mx-auto max-w-sm rounded-3xl border border-white/60 bg-white/60 p-8 shadow-xl backdrop-blur-xl sm:p-10">
      <h1 className="text-2xl font-bold text-slate-900">Create an account</h1>
      <form onSubmit={handleSubmit} className="mt-6 flex flex-col gap-4">
        <input
          placeholder="Full name"
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
          className={fieldClass}
          required
        />
        <input
          type="email"
          placeholder="Email"
          value={form.email}
          onChange={(e) => setForm({ ...form, email: e.target.value })}
          className={fieldClass}
          required
        />
        <input
          type="password"
          placeholder="Password (min 8 characters)"
          value={form.password}
          onChange={(e) => setForm({ ...form, password: e.target.value })}
          className={fieldClass}
          minLength={8}
          required
        />
        <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} className={fieldClass}>
          <option value="patient">Patient</option>
          <option value="caregiver">Caregiver</option>
          <option value="healthcare_professional">Healthcare professional</option>
        </select>
        {error && <p className="text-sm text-red-600">{error}</p>}
        <button
          type="submit"
          disabled={submitting}
          className="rounded-lg bg-brand-baltic px-4 py-2.5 text-sm font-semibold text-white shadow-lg shadow-brand-baltic/20 transition hover:-translate-y-0.5 hover:bg-brand-baltic-dark disabled:pointer-events-none disabled:opacity-50"
        >
          {submitting ? "Creating account..." : "Create account"}
        </button>
      </form>
    </div>
  );
}
