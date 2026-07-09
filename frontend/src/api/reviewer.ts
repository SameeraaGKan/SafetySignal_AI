import { apiClient } from "./client";
import type { ReportListItem } from "../lib/types";

export async function getQueue(queue: string): Promise<{ queue: string; reports: ReportListItem[] }> {
  const { data } = await apiClient.get("/reviewer/queues", { params: { queue } });
  return data;
}

export async function approveReport(reportId: string, reviewerNotes?: string) {
  const { data } = await apiClient.post(`/reports/${reportId}/approve`, { reviewer_notes: reviewerNotes ?? null });
  return data;
}

export async function requestFollowup(reportId: string, missingField: string, questionText: string) {
  const { data } = await apiClient.post(`/reports/${reportId}/request-followup`, {
    missing_field: missingField,
    question_text: questionText,
  });
  return data;
}

export async function markDuplicate(reportId: string, duplicateOfReportId: string) {
  const { data } = await apiClient.post(`/reports/${reportId}/mark-duplicate`, {
    duplicate_of_report_id: duplicateOfReportId,
  });
  return data;
}
