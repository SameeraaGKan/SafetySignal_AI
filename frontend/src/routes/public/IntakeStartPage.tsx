import { useState } from "react";
import { useNavigate } from "react-router-dom";

import * as intakeApi from "../../api/intake";
import { ReporterTypeSelector } from "../../components/intake/ReporterTypeSelector";
import { BackButton } from "../../components/shared/BackButton";

export function IntakeStartPage() {
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);

  async function handleSelect(reporterType: string) {
    setError(null);
    try {
      const { session_id } = await intakeApi.createSession(reporterType);
      navigate(`/intake/${session_id}/consent`);
    } catch {
      setError("Something went wrong starting your report. Please try again.");
    }
  }

  return (
    <div className="mx-auto max-w-lg rounded-3xl border border-white/60 bg-white/60 p-8 shadow-xl backdrop-blur-xl sm:p-10">
      <BackButton fallbackTo="/" label="Back to homepage" className="mb-5" />
      <h1 className="text-2xl font-bold text-slate-900">Report a side effect</h1>
      <p className="mt-2 text-slate-600">First, tell us a little about who's reporting.</p>
      <div className="mt-6">
        <ReporterTypeSelector onSelect={handleSelect} />
      </div>
      {error && <p className="mt-4 text-sm text-red-600">{error}</p>}
    </div>
  );
}
