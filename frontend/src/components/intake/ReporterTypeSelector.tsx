const OPTIONS: { value: string; label: string }[] = [
  { value: "patient", label: "I am the patient" },
  { value: "caregiver", label: "I am a caregiver or family member" },
  { value: "healthcare_professional", label: "I am a doctor, nurse, or pharmacist" },
];

export function ReporterTypeSelector({ onSelect }: { onSelect: (value: string) => void }) {
  return (
    <div className="flex flex-col gap-3">
      <p className="text-slate-700">Are you the patient, a caregiver, or a healthcare professional?</p>
      <div className="flex flex-col gap-2">
        {OPTIONS.map((opt) => (
          <button
            key={opt.value}
            onClick={() => onSelect(opt.value)}
            className="rounded-xl border border-slate-200 bg-white/70 px-4 py-3 text-left text-sm font-medium text-slate-800 shadow-sm transition hover:-translate-y-0.5 hover:border-brand-baltic hover:bg-brand-icy/25 hover:shadow-md"
          >
            {opt.label}
          </button>
        ))}
      </div>
    </div>
  );
}
