import { Link, useParams } from "react-router-dom";

export function SubmittedConfirmationPage() {
  const { reportId } = useParams<{ reportId: string }>();

  return (
    <div className="mx-auto max-w-lg rounded-3xl border border-white/60 bg-white/60 p-10 text-center shadow-xl backdrop-blur-xl sm:p-14">
      <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-green-100 text-2xl text-green-700">
        ✓
      </div>
      <h1 className="mt-4 text-2xl font-bold text-slate-900">Case submitted</h1>
      <p className="mt-3 text-slate-600">
        This case has been queued for pharmacovigilance review and will be processed by our extraction and
        triage agents shortly.
      </p>
      {reportId && <p className="mt-2 text-xs text-slate-400">Report ID: {reportId}</p>}
      <Link to="/" className="mt-8 inline-block text-sm text-brand-baltic underline">
        Return to homepage
      </Link>
    </div>
  );
}
