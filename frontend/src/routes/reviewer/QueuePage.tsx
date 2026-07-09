import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";

import * as reviewerApi from "../../api/reviewer";
import { QueueTable } from "../../components/reviewer/QueueTable";

const QUEUE_TITLES: Record<string, string> = {
  new: "New Reports",
  serious_urgent: "Serious / Urgent",
  missing_info: "Missing Info",
  ready_for_review: "Ready for Review",
  duplicate_check: "Duplicate Check",
};

export function QueuePage() {
  const [searchParams] = useSearchParams();
  const queue = searchParams.get("queue") || "new";

  const { data, isLoading, isError } = useQuery({
    queryKey: ["reviewer-queue", queue],
    queryFn: () => reviewerApi.getQueue(queue),
  });

  return (
    <div>
      <h1 className="mb-4 text-xl font-bold text-slate-900">{QUEUE_TITLES[queue] ?? queue}</h1>
      <div className="rounded-lg border border-slate-200 bg-white p-4">
        {isLoading && <p className="p-6 text-center text-sm text-slate-500">Loading...</p>}
        {isError && <p className="p-6 text-center text-sm text-red-600">Could not load this queue.</p>}
        {data && <QueueTable reports={data.reports} />}
      </div>
    </div>
  );
}
