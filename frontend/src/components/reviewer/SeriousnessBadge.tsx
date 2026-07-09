const COLORS: Record<string, string> = {
  urgent: "bg-red-100 text-red-800 border-red-300",
  serious: "bg-orange-100 text-orange-800 border-orange-300",
  non_serious: "bg-slate-100 text-slate-700 border-slate-300",
};

export function SeriousnessBadge({ seriousness }: { seriousness: string | null }) {
  if (!seriousness) {
    return <span className="rounded-full border border-slate-300 bg-slate-100 px-2.5 py-0.5 text-xs">Not triaged</span>;
  }
  return (
    <span className={`rounded-full border px-2.5 py-0.5 text-xs font-medium uppercase ${COLORS[seriousness] ?? ""}`}>
      {seriousness.replace("_", " ")}
    </span>
  );
}
