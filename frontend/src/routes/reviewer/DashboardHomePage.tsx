import { useQueries } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";

import * as reviewerApi from "../../api/reviewer";
import { QUEUE_THEME } from "../../lib/queueTheme";

export function DashboardHomePage() {
  const navigate = useNavigate();

  const results = useQueries({
    queries: QUEUE_THEME.map((section) => ({
      queryKey: ["reviewer-queue", section.key],
      queryFn: () => reviewerApi.getQueue(section.key),
      refetchInterval: 15000,
    })),
  });

  const loading = results.some((r) => r.isLoading);

  // A report can appear in more than one queue (e.g. serious AND missing info),
  // so the real total is the distinct report_id count across all queues, not a sum.
  const distinctReportIds = new Set<string>();
  results.forEach((r) => r.data?.reports.forEach((rep) => distinctReportIds.add(rep.report_id)));
  const totalActive = loading ? null : distinctReportIds.size;

  const counts = QUEUE_THEME.map((section, i) => results[i].data?.reports.length ?? 0);
  const maxCount = Math.max(1, ...counts);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-xl font-bold text-[#0b0b0b]">Overview</h1>
        <p className="text-sm text-[#52514e]">Live counts across every review queue, updated automatically.</p>
      </div>

      <div className="rounded-xl border border-[rgba(11,11,11,0.1)] bg-white p-6">
        <p className="text-sm font-medium text-[#52514e]">Total active cases</p>
        <p className="mt-1 text-5xl font-semibold text-[#0b0b0b]">{loading ? "—" : totalActive}</p>
        <p className="mt-1 text-xs text-[#898781]">Distinct reports currently in any queue below.</p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {QUEUE_THEME.map((section, i) => {
          const result = results[i];
          const count = result.data?.reports.length;
          return (
            <button
              key={section.key}
              onClick={() => navigate(`/reviewer/queue?queue=${section.key}`)}
              className="flex flex-col items-start gap-3 rounded-xl border border-[rgba(11,11,11,0.1)] bg-white p-5 text-left shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
            >
              <span
                className="flex h-9 w-9 items-center justify-center rounded-lg"
                style={{ backgroundColor: `${section.accent}1a`, color: section.accent }}
              >
                {section.icon}
              </span>
              <span className="text-sm font-medium text-[#52514e]">{section.label}</span>
              <span className="text-3xl font-semibold text-[#0b0b0b]">
                {result.isLoading ? "…" : result.isError ? "—" : count}
              </span>
              <span className="text-xs text-[#898781]">{section.description}</span>
            </button>
          );
        })}
      </div>

      <div className="rounded-xl border border-[rgba(11,11,11,0.1)] bg-white p-6">
        <p className="mb-5 text-sm font-medium text-[#52514e]">Queue distribution</p>
        <div className="flex flex-col gap-4">
          {QUEUE_THEME.map((section, i) => {
            const count = counts[i];
            const widthPct = loading ? 0 : Math.max(4, (count / maxCount) * 100);
            return (
              <button
                key={section.key}
                onClick={() => navigate(`/reviewer/queue?queue=${section.key}`)}
                className="group flex items-center gap-4 text-left"
              >
                <span className="w-36 shrink-0 truncate text-sm text-[#52514e] group-hover:text-[#0b0b0b]">
                  {section.label}
                </span>
                <span className="h-2.5 flex-1 overflow-hidden rounded-full bg-[#f0efec]">
                  <span
                    className="block h-full rounded-full transition-all"
                    style={{ width: `${widthPct}%`, backgroundColor: section.accent }}
                  />
                </span>
                <span className="w-6 shrink-0 text-right text-sm font-medium tabular-nums text-[#0b0b0b]">
                  {loading ? "" : count}
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
