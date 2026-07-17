import type { ReactNode } from "react";

/**
 * Per-queue visual identity, shared by the sidebar, KPI cards, and the queue
 * distribution bars — one accent per queue, bound to its identity (never
 * reassigned by rank/position), per the dataviz skill's color rules.
 *
 * "Ready for review" / "Missing info" / "Serious & urgent" carry real status
 * meaning (good / warning / critical) so they use the reserved status palette.
 * "New" and "Duplicate check" are identity, not severity, so they use
 * categorical slots instead of borrowing a status color.
 */
export interface QueueTheme {
  key: string;
  label: string;
  description: string;
  accent: string;
  icon: ReactNode;
}

function Icon({ path }: { path: string }) {
  return (
    <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth={1.6} className="h-5 w-5">
      <path d={path} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export const QUEUE_THEME: QueueTheme[] = [
  {
    key: "new",
    label: "New Reports",
    description: "Newly submitted cases awaiting first review.",
    accent: "#22577A",
    icon: <Icon path="M3 8.5 10 3l7 5.5M4 8v8h12V8M8.5 16v-4h3v4" />,
  },
  {
    key: "serious_urgent",
    label: "Serious / Urgent",
    description: "Cases flagged serious or needing urgent attention.",
    accent: "#d03b3b",
    icon: <Icon path="M10 3 2 17h16L10 3Zm0 5.5v3.5M10 14.2v.1" />,
  },
  {
    key: "missing_info",
    label: "Missing Info",
    description: "The AI pipeline needs follow-up before this case is usable.",
    accent: "#fab219",
    icon: <Icon path="M10 18a8 8 0 1 0 0-16 8 8 0 0 0 0 16Zm0-5.5v-.4c0-1 1.6-1.2 1.6-2.6a1.6 1.6 0 1 0-3.1-.5M10 14.2v.1" />,
  },
  {
    key: "ready_for_review",
    label: "Ready for Review",
    description: "Structured and complete — ready for a reviewer decision.",
    accent: "#0ca30c",
    icon: <Icon path="M4 10.5 8 14l8-8" />,
  },
  {
    key: "duplicate_check",
    label: "Duplicate Check",
    description: "A potential duplicate was detected automatically.",
    accent: "#380036",
    icon: <Icon path="M6.5 6.5h9v9h-9v-9Zm-2.5-2.5h9v2.5m-9-2.5v9h2.5" />,
  },
];

export const QUEUE_THEME_BY_KEY: Record<string, QueueTheme> = Object.fromEntries(
  QUEUE_THEME.map((q) => [q.key, q])
);
