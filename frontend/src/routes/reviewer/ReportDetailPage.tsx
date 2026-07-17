import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "react-router-dom";

import * as reportsApi from "../../api/reports";
import * as reviewerApi from "../../api/reviewer";
import { EmergencyWarningBanner } from "../../components/chat/EmergencyWarningBanner";
import { BackButton } from "../../components/shared/BackButton";
import { CompletenessScoreBadge } from "../../components/reviewer/CompletenessScoreBadge";
import { ExportMenu } from "../../components/reviewer/ExportMenu";
import { MissingInfoPanel } from "../../components/reviewer/MissingInfoPanel";
import { NarrativeSideBySide } from "../../components/reviewer/NarrativeSideBySide";
import { ReviewerActionsBar } from "../../components/reviewer/ReviewerActionsBar";
import { SeriousnessBadge } from "../../components/reviewer/SeriousnessBadge";
import { StructuredFieldsPanel } from "../../components/reviewer/StructuredFieldsPanel";

export function ReportDetailPage() {
  const { reportId } = useParams<{ reportId: string }>();
  const queryClient = useQueryClient();

  const { data: report, isLoading, isError } = useQuery({
    queryKey: ["report", reportId],
    queryFn: () => reportsApi.getReport(reportId!),
    enabled: !!reportId,
    refetchInterval: (query) => (query.state.data?.generated_narrative ? false : 2000),
  });

  function invalidate() {
    queryClient.invalidateQueries({ queryKey: ["report", reportId] });
  }

  const approveMutation = useMutation({
    mutationFn: (notes?: string) => reviewerApi.approveReport(reportId!, notes),
    onSuccess: invalidate,
  });
  const followupMutation = useMutation({
    mutationFn: ({ missingField, questionText }: { missingField: string; questionText: string }) =>
      reviewerApi.requestFollowup(reportId!, missingField, questionText),
    onSuccess: invalidate,
  });
  const duplicateMutation = useMutation({
    mutationFn: (duplicateOfReportId: string) => reviewerApi.markDuplicate(reportId!, duplicateOfReportId),
    onSuccess: invalidate,
  });

  if (isLoading) return <p className="text-sm text-slate-500">Loading report...</p>;
  if (isError || !report) return <p className="text-sm text-red-600">Could not load this report.</p>;

  const isBusy = approveMutation.isPending || followupMutation.isPending || duplicateMutation.isPending;

  return (
    <div className="flex flex-col gap-4">
      <BackButton fallbackTo="/reviewer" label="Back" />

      {report.show_emergency_warning && <EmergencyWarningBanner />}

      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-bold text-slate-900">Report {report.report_id.slice(0, 8)}</h1>
        <SeriousnessBadge seriousness={report.seriousness_flag} />
        <CompletenessScoreBadge score={report.completeness_score} band={report.completeness_band} />
        <span className="rounded-full border border-slate-300 bg-slate-100 px-2.5 py-0.5 text-xs capitalize">
          {report.status.replace("_", " ")}
        </span>
      </div>

      <div className="flex flex-wrap gap-1">
        {report.triage_categories.map((c) => (
          <span key={c} className="rounded-full bg-slate-200 px-2 py-0.5 text-xs text-slate-700">
            {c.replace(/_/g, " ")}
          </span>
        ))}
      </div>

      <NarrativeSideBySide originalText={report.original_text} generatedNarrative={report.generated_narrative} />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <StructuredFieldsPanel patient={report.patient} products={report.products} events={report.events} />
        <MissingInfoPanel followups={report.followups} />
      </div>

      <ReviewerActionsBar
        isBusy={isBusy}
        onApprove={(notes) => approveMutation.mutate(notes)}
        onRequestFollowup={(missingField, questionText) => followupMutation.mutate({ missingField, questionText })}
        onMarkDuplicate={(id) => duplicateMutation.mutate(id)}
      />

      <div className="rounded-lg border border-slate-200 bg-white p-4">
        <h3 className="mb-2 text-sm font-semibold text-slate-700">Export</h3>
        <ExportMenu reportId={report.report_id} />
      </div>
    </div>
  );
}
