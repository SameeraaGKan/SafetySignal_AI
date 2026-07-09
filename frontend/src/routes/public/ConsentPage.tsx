import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import * as intakeApi from "../../api/intake";
import { NonDiagnosticDisclaimer } from "../../components/chat/NonDiagnosticDisclaimer";

export function ConsentPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const navigate = useNavigate();
  const [checked, setChecked] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleContinue() {
    if (!sessionId || !checked) return;
    setSubmitting(true);
    setError(null);
    try {
      await intakeApi.giveConsent(sessionId, true);
      navigate(`/intake/${sessionId}`);
    } catch {
      setError("Something went wrong. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-lg px-4 py-12">
      <h1 className="text-2xl font-bold text-slate-900">Before we start</h1>
      <p className="mt-3 text-slate-600">
        The information you share will be used to create a safety report reviewed by a trained
        pharmacovigilance team. You do not need to prove that the medicine caused the reaction — we're
        simply gathering what you observed. You can stop at any time.
      </p>
      <div className="mt-6">
        <NonDiagnosticDisclaimer />
      </div>
      <label className="mt-6 flex items-start gap-2 text-sm text-slate-700">
        <input
          type="checkbox"
          checked={checked}
          onChange={(e) => setChecked(e.target.checked)}
          className="mt-1"
        />
        I understand and consent to sharing this information with the safety team for the purpose of
        adverse event reporting.
      </label>
      {error && <p className="mt-2 text-sm text-red-600">{error}</p>}
      <button
        onClick={handleContinue}
        disabled={!checked || submitting}
        className="mt-6 w-full rounded-md bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {submitting ? "Starting..." : "Continue"}
      </button>
    </div>
  );
}
