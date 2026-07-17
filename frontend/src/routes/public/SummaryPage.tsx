import { Link, useParams } from "react-router-dom";

import { NonDiagnosticDisclaimer } from "../../components/chat/NonDiagnosticDisclaimer";

export function SummaryPage() {
  const { sessionId } = useParams<{ sessionId: string }>();

  return (
    <div className="mx-auto max-w-lg rounded-3xl border border-white/60 bg-white/60 p-10 text-center shadow-xl backdrop-blur-xl sm:p-14">
      <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-green-100 text-2xl text-green-700">
        ✓
      </div>
      <h1 className="mt-4 text-2xl font-bold text-slate-900">Thank you for your report</h1>
      <p className="mt-3 text-slate-600">
        Your report has been submitted and is being reviewed by our safety team. If we need any more
        information, we'll follow up.
      </p>
      {sessionId && (
        <p className="mt-2 text-xs text-slate-400">Reference: {sessionId}</p>
      )}
      <div className="mt-6">
        <NonDiagnosticDisclaimer />
      </div>
      <Link to="/" className="mt-8 inline-block text-sm text-brand-baltic underline">
        Return to homepage
      </Link>
    </div>
  );
}
