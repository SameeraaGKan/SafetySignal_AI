import { API_BASE_URL } from "./client";

export function exportUrl(reportId: string, format: "json" | "csv" | "pdf"): string {
  return `${API_BASE_URL}/reports/${reportId}/export?format=${format}`;
}
