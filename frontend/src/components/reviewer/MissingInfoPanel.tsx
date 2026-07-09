import type { FollowUpOut } from "../../lib/types";

export function MissingInfoPanel({ followups }: { followups: FollowUpOut[] }) {
  const pending = followups.filter((f) => f.status === "pending");
  const answered = followups.filter((f) => f.status !== "pending");

  if (followups.length === 0) {
    return (
      <div className="rounded-lg border border-slate-200 bg-white p-4">
        <h3 className="mb-1 text-sm font-semibold text-slate-700">Missing Information</h3>
        <p className="text-sm text-slate-400">No follow-up questions on file.</p>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <h3 className="mb-2 text-sm font-semibold text-slate-700">Missing Information</h3>
      {pending.length > 0 && (
        <ul className="mb-3 space-y-2">
          {pending.map((f) => (
            <li key={f.followup_id} className="rounded-md bg-amber-50 border border-amber-200 p-2 text-sm">
              <span className="font-medium text-amber-800">{f.missing_field}:</span> {f.question_asked}
            </li>
          ))}
        </ul>
      )}
      {answered.length > 0 && (
        <ul className="space-y-2">
          {answered.map((f) => (
            <li key={f.followup_id} className="rounded-md bg-slate-50 border border-slate-200 p-2 text-sm text-slate-500">
              <span className="font-medium">{f.missing_field}</span> — {f.response_received}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
