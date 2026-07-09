import { apiClient } from "../../api/client";

async function downloadExport(reportId: string, format: "json" | "csv" | "pdf") {
  const response = await apiClient.get(`/reports/${reportId}/export`, {
    params: { format },
    responseType: "blob",
  });
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", `report_${reportId}.${format}`);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export function ExportMenu({ reportId }: { reportId: string }) {
  return (
    <div className="flex gap-2">
      {(["csv", "json", "pdf"] as const).map((format) => (
        <button
          key={format}
          onClick={() => downloadExport(reportId, format)}
          className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium uppercase hover:bg-slate-50"
        >
          Export {format}
        </button>
      ))}
    </div>
  );
}
