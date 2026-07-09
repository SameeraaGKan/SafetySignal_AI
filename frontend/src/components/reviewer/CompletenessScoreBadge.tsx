const BAND_COLORS: Record<string, string> = {
  pv_ready: "bg-green-100 text-green-800 border-green-300",
  minor_followup: "bg-lime-100 text-lime-800 border-lime-300",
  incomplete_usable: "bg-amber-100 text-amber-800 border-amber-300",
  needs_major_followup: "bg-red-100 text-red-800 border-red-300",
};

const BAND_LABELS: Record<string, string> = {
  pv_ready: "PV-ready",
  minor_followup: "Minor follow-up needed",
  incomplete_usable: "Incomplete but usable",
  needs_major_followup: "Needs major follow-up",
};

export function CompletenessScoreBadge({ score, band }: { score: number | null; band: string | null }) {
  if (score === null || band === null) {
    return <span className="rounded-full border border-slate-300 bg-slate-100 px-2.5 py-0.5 text-xs">Not yet scored</span>;
  }
  return (
    <span className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${BAND_COLORS[band] ?? ""}`}>
      {score}% — {BAND_LABELS[band] ?? band}
    </span>
  );
}
