import { useLocation } from "react-router-dom";

const GUIDED_STEPS = ["Who's reporting", "Consent", "Tell us what happened", "Submitted"];
const MANUAL_STEPS = ["Case details", "Submitted"];

/**
 * Figures out which step of which intake flow we're on purely from the URL
 * shape, so no page has to remember to report its own progress:
 *   /intake                              -> guided step 0
 *   /intake/:sessionId/consent           -> guided step 1
 *   /intake/:sessionId                   -> guided step 2 (the chat itself)
 *   /intake/:sessionId/summary           -> guided step 3
 *   /intake/manual                       -> manual step 0
 *   /intake/manual/:reportId/confirmation-> manual step 1
 * Returns null outside the intake flow (landing, login, register), where no
 * stepper should render at all.
 */
function useIntakeProgress(): { steps: string[]; currentIndex: number } | null {
  const { pathname } = useLocation();
  if (!pathname.startsWith("/intake")) return null;

  if (pathname.startsWith("/intake/manual")) {
    return { steps: MANUAL_STEPS, currentIndex: pathname.includes("/confirmation") ? 1 : 0 };
  }
  if (pathname === "/intake") return { steps: GUIDED_STEPS, currentIndex: 0 };
  if (pathname.endsWith("/consent")) return { steps: GUIDED_STEPS, currentIndex: 1 };
  if (pathname.endsWith("/summary")) return { steps: GUIDED_STEPS, currentIndex: 3 };
  // /intake/:sessionId (the chat)
  return { steps: GUIDED_STEPS, currentIndex: 2 };
}

export function IntakeStepper() {
  const progress = useIntakeProgress();
  if (!progress) return null;
  const { steps, currentIndex } = progress;

  return (
    <aside className="w-56 shrink-0">
      <div className="rounded-2xl border border-white/60 bg-white/60 p-5 shadow-sm backdrop-blur-xl">
        <p className="mb-4 text-xs font-semibold uppercase tracking-wide text-slate-500">Your progress</p>
        <ol className="flex flex-col gap-0">
          {steps.map((label, i) => {
            const state = i < currentIndex ? "done" : i === currentIndex ? "current" : "upcoming";
            return (
              <li key={label} className="flex gap-3">
                <div className="flex flex-col items-center">
                  <span
                    className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${
                      state === "done"
                        ? "bg-brand-baltic text-white"
                        : state === "current"
                          ? "bg-white text-brand-baltic ring-2 ring-brand-baltic"
                          : "bg-slate-100 text-slate-400"
                    }`}
                  >
                    {state === "done" ? "✓" : i + 1}
                  </span>
                  {i < steps.length - 1 && (
                    <span className={`w-px flex-1 ${state === "done" ? "bg-brand-baltic" : "bg-slate-200"}`} style={{ minHeight: 24 }} />
                  )}
                </div>
                <span
                  className={`pb-6 text-sm ${
                    state === "current" ? "font-semibold text-slate-900" : state === "done" ? "text-slate-700" : "text-slate-400"
                  }`}
                >
                  {label}
                </span>
              </li>
            );
          })}
        </ol>
      </div>
    </aside>
  );
}
