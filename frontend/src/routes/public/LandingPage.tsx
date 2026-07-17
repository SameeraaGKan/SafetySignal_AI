import { Link } from "react-router-dom";

import { NonDiagnosticDisclaimer } from "../../components/chat/NonDiagnosticDisclaimer";

const STEPS: { title: string; desc: string; path: string }[] = [
  {
    title: "Tell your story",
    desc: "Describe what happened in your own words, one gentle question at a time — no forms, no medical jargon.",
    path: "M4 5.5h12v8H9l-3 3v-3H4v-8Z",
  },
  {
    title: "AI structures it",
    desc: "Our agents extract the details a safety team needs, score how complete the case is, and flag anything urgent.",
    path: "M10 3v2.5M10 14.5V17M3 10h2.5M14.5 10H17M5.6 5.6l1.8 1.8M12.6 12.6l1.8 1.8M14.4 5.6l-1.8 1.8M7.4 12.6l-1.8 1.8M10 7.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5Z",
  },
  {
    title: "A human reviews it",
    desc: "A trained pharmacovigilance reviewer checks every case before anything happens next.",
    path: "M10 3 4 5.5v4.2c0 4 2.6 6.6 6 7.8 3.4-1.2 6-3.8 6-7.8V5.5L10 3Zm-2.3 7 1.6 1.6L13 8.2",
  },
];

function StepIcon({ path }: { path: string }) {
  return (
    <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth={1.5} className="h-5 w-5">
      <path d={path} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function LandingPage() {
  return (
    <div className="flex flex-col gap-24">
      {/* Hero */}
      <div className="grid items-center gap-14 pt-6 lg:grid-cols-2">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-brand-baltic/20 bg-brand-icy/30 px-3 py-1 text-xs font-medium text-brand-baltic">
            Pharmacovigilance intake, reimagined
          </span>
          <h1 className="mt-5 text-4xl font-bold leading-[1.1] tracking-tight text-slate-900 sm:text-5xl">
            Report a side effect, <span className="text-brand-baltic">without the paperwork.</span>
          </h1>
          <p className="mt-5 max-w-md text-lg text-slate-600">
            A guided, empathetic conversation for patients, caregivers, and healthcare professionals
            — turned into structured, reviewer-ready safety data automatically.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-5">
            <Link
              to="/intake"
              className="rounded-xl bg-brand-baltic px-7 py-3.5 text-base font-semibold text-white shadow-lg shadow-brand-baltic/25 transition hover:-translate-y-0.5 hover:bg-brand-baltic-dark"
            >
              I want to report a side effect
            </Link>
            <Link to="/intake/manual" className="text-sm font-medium text-brand-baltic hover:underline">
              I'm a doctor or hospital — enter a case manually →
            </Link>
          </div>
        </div>

        {/* Hero visual: a live preview of the actual guided chat, not a stock photo. */}
        <div className="relative mx-auto w-full max-w-sm">
          <div className="absolute -right-4 -top-6 z-10 rotate-3 rounded-2xl border border-white/70 bg-white/80 px-4 py-2.5 text-xs font-medium text-slate-700 shadow-lg backdrop-blur-xl">
            <span className="mr-1.5 inline-block h-2 w-2 rounded-full bg-green-500 align-middle" />
            Reviewed by a human before anything happens
          </div>

          <div className="rounded-3xl border border-white/60 bg-white/70 p-5 shadow-2xl backdrop-blur-xl">
            <div className="mb-4 flex items-center gap-2 border-b border-slate-200/70 pb-3">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-baltic text-xs font-bold text-white">
                S
              </span>
              <span className="text-sm font-semibold text-slate-800">Guided intake</span>
            </div>
            <div className="flex flex-col gap-2.5">
              <div className="max-w-[85%] rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm text-slate-700">
                What medicine were you taking?
              </div>
              <div className="ml-auto max-w-[75%] rounded-lg bg-brand-baltic px-3.5 py-2 text-sm text-white">
                Lisinopril, for blood pressure
              </div>
              <div className="max-w-[85%] rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm text-slate-700">
                Thank you. When did the reaction start?
              </div>
            </div>
          </div>

          <div className="absolute -bottom-5 -left-5 rounded-2xl border border-white/70 bg-white/80 px-4 py-2.5 text-xs font-medium text-slate-700 shadow-lg backdrop-blur-xl">
            <span className="mr-1.5 inline-block h-2 w-2 rounded-full bg-brand-baltic align-middle" />
            One question at a time
          </div>
        </div>
      </div>

      {/* How it works */}
      <div>
        <h2 className="text-center text-2xl font-bold text-slate-900">How it works</h2>
        <div className="mt-10 grid gap-5 sm:grid-cols-3">
          {STEPS.map((step, i) => (
            <div
              key={step.title}
              className="rounded-2xl border border-white/60 bg-white/60 p-6 shadow-sm backdrop-blur-xl"
            >
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-icy/30 text-brand-baltic">
                <StepIcon path={step.path} />
              </div>
              <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-brand-baltic">
                Step {i + 1}
              </p>
              <h3 className="mt-1 text-base font-semibold text-slate-900">{step.title}</h3>
              <p className="mt-2 text-sm text-slate-600">{step.desc}</p>
            </div>
          ))}
        </div>
      </div>

      <NonDiagnosticDisclaimer />
    </div>
  );
}
