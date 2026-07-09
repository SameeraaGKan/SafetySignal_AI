export function EmergencyWarningBanner() {
  return (
    <div className="rounded-md border-2 border-red-400 bg-red-50 p-4 text-sm font-medium text-red-900" role="alert">
      <strong className="block text-base">If this is a medical emergency, call emergency services now.</strong>
      What you described may need immediate medical attention. This tool is for reporting only — it cannot
      call for help or provide treatment.
    </div>
  );
}
