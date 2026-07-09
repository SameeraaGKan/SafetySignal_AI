import { apiClient } from "./client";
import type { ReportDetail } from "../lib/types";

export async function getReport(reportId: string): Promise<ReportDetail> {
  const { data } = await apiClient.get(`/reports/${reportId}`);
  return data;
}

export async function patchReport(reportId: string, payload: Record<string, unknown>): Promise<ReportDetail> {
  const { data } = await apiClient.patch(`/reports/${reportId}`, payload);
  return data;
}
