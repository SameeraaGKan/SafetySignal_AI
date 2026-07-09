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
            className="rounded-md border border-slate-300 bg-white px-4 py-3 text-left text-sm font-medium hover:border-blue-500 hover:bg-blue-50"
          >
            {opt.label}
          </button>
        ))}
      </div>
    </div>
  );
}
