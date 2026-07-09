import type { EventOut, PatientOut, ProductOut } from "../../lib/types";

function ConfidenceDot({ confidence }: { confidence: number | null }) {
  if (confidence === null) return null;
  const color = confidence >= 0.8 ? "bg-green-500" : confidence >= 0.5 ? "bg-amber-500" : "bg-red-500";
  return <span className={`inline-block h-2 w-2 rounded-full ${color}`} title={`AI confidence: ${confidence}`} />;
}

function Field({ label, value, confidence }: { label: string; value: string | number | null | undefined; confidence?: number | null }) {
  return (
    <div className="flex items-center justify-between border-b border-slate-100 py-2 text-sm">
      <span className="text-slate-500">{label}</span>
      <span className="flex items-center gap-2 font-medium text-slate-800">
        {value ?? <span className="text-slate-400">—</span>}
        {confidence !== undefined && <ConfidenceDot confidence={confidence ?? null} />}
      </span>
    </div>
  );
}

export function StructuredFieldsPanel({
  patient,
  products,
  events,
}: {
  patient: PatientOut | null;
  products: ProductOut[];
  events: EventOut[];
}) {
  const suspect = products.find((p) => p.suspect_flag) ?? products[0];
  const primaryEvent = events[0];

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <h3 className="mb-2 text-sm font-semibold text-slate-700">AI-Extracted Fields</h3>
      <Field label="Patient initials" value={patient?.initials} confidence={patient?.ai_confidence} />
      <Field label="Age" value={patient?.age ? `${patient.age} ${patient.age_unit ?? ""}` : null} />
      <Field label="Sex" value={patient?.sex} />
      <Field label="Suspect product" value={suspect?.product_name} confidence={suspect?.ai_confidence} />
      <Field label="Dose" value={suspect?.dose} />
      <Field label="Indication" value={suspect?.indication} />
      <Field label="Event" value={primaryEvent?.event_term} confidence={primaryEvent?.ai_confidence} />
      <Field label="Outcome" value={primaryEvent?.outcome} />
      <Field
        label="Hospitalized"
        value={primaryEvent?.hospitalized === null || primaryEvent?.hospitalized === undefined ? null : primaryEvent.hospitalized ? "Yes" : "No"}
      />
    </div>
  );
}
