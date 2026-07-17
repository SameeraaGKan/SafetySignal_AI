import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";

import * as reviewerApi from "../../api/reviewer";
import { BackButton } from "../../components/shared/BackButton";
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
    <div className="flex flex-col gap-4">
      <BackButton fallbackTo="/reviewer" label="Back to Overview" />
      <h1 className="text-xl font-bold text-[#0b0b0b]">{QUEUE_TITLES[queue] ?? queue}</h1>
      <div className="rounded-xl border border-[rgba(11,11,11,0.1)] bg-white p-4">
        {isLoading && <p className="p-6 text-center text-sm text-slate-500">Loading...</p>}
        {isError && <p className="p-6 text-center text-sm text-red-600">Could not load this queue.</p>}
        {data && <QueueTable reports={data.reports} />}
      </div>
    </div>
  );
}
