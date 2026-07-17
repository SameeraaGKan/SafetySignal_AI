import { useLocation, useNavigate } from "react-router-dom";

interface BackButtonProps {
  /** Where to go if there's no in-app history to step back into (e.g. a direct link or a page refresh). */
  fallbackTo: string;
  label?: string;
  className?: string;
}

export function BackButton({ fallbackTo, label = "Back", className = "" }: BackButtonProps) {
  const navigate = useNavigate();
  const location = useLocation();

  // React Router gives the initial load's location a key of "default" — anything
  // else means we actually navigated here from somewhere else in this session,
  // so real browser-history back is safe and returns you to the exact place
  // (the specific queue, the step you came from) rather than always the parent.
  const hasInAppHistory = location.key !== "default";

  function handleClick() {
    if (hasInAppHistory) {
      navigate(-1);
    } else {
      navigate(fallbackTo);
    }
  }

  return (
    <button
      onClick={handleClick}
      className={`flex w-fit items-center gap-1.5 text-sm font-medium text-slate-500 transition-colors hover:text-slate-900 ${className}`}
    >
      <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth={1.8} className="h-4 w-4">
        <path d="M12.5 15 7.5 10l5-5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      {label}
    </button>
  );
}
