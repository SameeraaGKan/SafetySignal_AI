import { Link } from "react-router-dom";

import { NonDiagnosticDisclaimer } from "../../components/chat/NonDiagnosticDisclaimer";

export function LandingPage() {
  return (
    <div className="mx-auto max-w-2xl px-4 py-16 text-center">
      <h1 className="text-3xl font-bold text-slate-900">SafeSignal AI</h1>
      <p className="mt-3 text-lg text-slate-600">
        A guided, empathetic way to report a suspected side effect from a medicine — for patients,
        caregivers, and healthcare professionals.
      </p>
      <div className="mt-8 flex flex-col items-center gap-3">
        <Link
          to="/intake"
          className="rounded-md bg-blue-600 px-6 py-3 text-base font-semibold text-white hover:bg-blue-700"
        >
          I want to report a side effect
        </Link>
        <Link to="/intake/manual" className="text-sm text-blue-700 underline">
          I'm a doctor or hospital — enter a case manually
        </Link>
      </div>
      <div className="mt-10 text-left">
        <NonDiagnosticDisclaimer />
      </div>
    </div>
  );
}
