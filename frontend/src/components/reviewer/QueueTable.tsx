import { Link } from "react-router-dom";

import type { ReportListItem } from "../../lib/types";
import { CompletenessScoreBadge } from "./CompletenessScoreBadge";
import { SeriousnessBadge } from "./SeriousnessBadge";

export function QueueTable({ reports }: { reports: ReportListItem[] }) {
  if (reports.length === 0) {
    return <p className="p-6 text-center text-sm text-slate-500">No reports in this queue.</p>;
  }

  return (
    <table className="w-full text-left text-sm">
      <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
        <tr>
          <th className="py-2 pr-4">Reporter</th>
          <th className="py-2 pr-4">Status</th>
          <th className="py-2 pr-4">Seriousness</th>
          <th className="py-2 pr-4">Completeness</th>
          <th className="py-2 pr-4">Submitted</th>
        </tr>
      </thead>
      <tbody>
        {reports.map((r) => (
          <tr key={r.report_id} className="border-b border-slate-100 hover:bg-slate-50">
            <td className="py-3 pr-4">
              <Link to={`/reviewer/reports/${r.report_id}`} className="font-medium text-brand-baltic hover:underline">
                {r.reporter_type.replace("_", " ")}
              </Link>
            </td>
            <td className="py-3 pr-4 capitalize">{r.status.replace("_", " ")}</td>
            <td className="py-3 pr-4">
              <SeriousnessBadge seriousness={r.seriousness_flag} />
            </td>
            <td className="py-3 pr-4">
              <CompletenessScoreBadge score={r.completeness_score} band={r.completeness_band} />
            </td>
            <td className="py-3 pr-4 text-slate-500">{new Date(r.created_at).toLocaleString()}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
