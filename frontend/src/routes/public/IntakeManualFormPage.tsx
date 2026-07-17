import { useState } from "react";
import { useNavigate } from "react-router-dom";

import * as intakeApi from "../../api/intake";
import { NonDiagnosticDisclaimer } from "../../components/chat/NonDiagnosticDisclaimer";
import { BackButton } from "../../components/shared/BackButton";

export function IntakeManualFormPage() {
  const navigate = useNavigate();
  const [note, setNote] = useState("");
  const [reporterType, setReporterType] = useState("healthcare_professional");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!note.trim()) return;
    setSubmitting(true);
    setError(null);
    try {
      const { report_id } = await intakeApi.manualIntake({ reporter_type: reporterType, pasted_note: note });
      navigate(`/intake/manual/${report_id}/confirmation`);
    } catch {
      setError("Something went wrong submitting this case. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  const fieldClass =
    "mt-1 block w-full rounded-lg border border-slate-200 bg-white/80 px-3.5 py-2.5 text-sm focus:border-brand-baltic focus:outline-none focus:ring-2 focus:ring-brand-baltic/30";

  return (
    <div className="mx-auto max-w-2xl rounded-3xl border border-white/60 bg-white/60 p-8 shadow-xl backdrop-blur-xl sm:p-10">
      <BackButton fallbackTo="/" className="mb-5" />
      <h1 className="text-2xl font-bold text-slate-900">Enter a case manually</h1>
      <p className="mt-2 text-slate-600">
        For doctors, nurses, pharmacists, or hospitals. Paste a clinical note or describe the suspected
        adverse event, and our extraction agent will structure it for the safety team to review.
      </p>
      <div className="mt-4">
        <NonDiagnosticDisclaimer />
      </div>
      <form onSubmit={handleSubmit} className="mt-6 flex flex-col gap-4">
        <label className="text-sm font-medium text-slate-700">
          Your role
          <select value={reporterType} onChange={(e) => setReporterType(e.target.value)} className={fieldClass}>
            <option value="healthcare_professional">Doctor / Nurse / Pharmacist</option>
            <option value="hospital">Hospital</option>
            <option value="pharmacy">Pharmacy</option>
            <option value="field_team">Field team</option>
          </select>
        </label>
        <label className="text-sm font-medium text-slate-700">
          Clinical note or case description
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            rows={10}
            className={fieldClass}
            placeholder="e.g. Patient on new antibiotic developed a rash on day 3. No hospitalization. Medicine discontinued, rash resolving."
          />
        </label>
        {error && <p className="text-sm text-red-600">{error}</p>}
        <button
          type="submit"
          disabled={submitting || !note.trim()}
          className="rounded-lg bg-brand-baltic px-4 py-3 text-sm font-semibold text-white shadow-lg shadow-brand-baltic/20 transition hover:-translate-y-0.5 hover:bg-brand-baltic-dark disabled:pointer-events-none disabled:opacity-50"
        >
          {submitting ? "Submitting..." : "Submit case"}
        </button>
      </form>
    </div>
  );
}
