export function NarrativeSideBySide({ originalText, generatedNarrative }: { originalText: string; generatedNarrative: string | null }) {
  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
      <div className="rounded-lg border border-slate-200 bg-white p-4">
        <h3 className="mb-2 text-sm font-semibold text-slate-700">Human Story (raw)</h3>
        <p className="whitespace-pre-wrap text-sm text-slate-700">{originalText || "(no narrative captured)"}</p>
      </div>
      <div className="rounded-lg border border-slate-200 bg-white p-4">
        <h3 className="mb-2 text-sm font-semibold text-slate-700">Generated PV Narrative</h3>
        <p className="whitespace-pre-wrap text-sm text-slate-700">
          {generatedNarrative || "(not yet generated — pipeline may still be running)"}
        </p>
      </div>
    </div>
  );
}
