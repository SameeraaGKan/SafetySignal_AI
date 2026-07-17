import { useState } from "react";

interface Props {
  onApprove: (notes?: string) => void;
  onRequestFollowup: (missingField: string, questionText: string) => void;
  onMarkDuplicate: (duplicateOfReportId: string) => void;
  isBusy: boolean;
}

export function ReviewerActionsBar({ onApprove, onRequestFollowup, onMarkDuplicate, isBusy }: Props) {
  const [notes, setNotes] = useState("");
  const [showFollowupForm, setShowFollowupForm] = useState(false);
  const [missingField, setMissingField] = useState("");
  const [questionText, setQuestionText] = useState("");
  const [showDuplicateForm, setShowDuplicateForm] = useState(false);
  const [duplicateId, setDuplicateId] = useState("");

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <h3 className="mb-2 text-sm font-semibold text-slate-700">Reviewer Actions</h3>
      <textarea
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
        placeholder="Reviewer notes (optional)"
        className="mb-3 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
        rows={2}
      />
      <div className="flex flex-wrap gap-2">
        <button
          onClick={() => onApprove(notes || undefined)}
          disabled={isBusy}
          className="rounded-md bg-green-600 px-3 py-2 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
        >
          Approve
        </button>
        <button
          onClick={() => setShowFollowupForm((v) => !v)}
          className="rounded-md border border-slate-300 px-3 py-2 text-sm font-medium hover:bg-slate-50"
        >
          Request follow-up
        </button>
        <button
          onClick={() => setShowDuplicateForm((v) => !v)}
          className="rounded-md border border-slate-300 px-3 py-2 text-sm font-medium hover:bg-slate-50"
        >
          Mark duplicate
        </button>
      </div>

      {showFollowupForm && (
        <div className="mt-3 flex flex-col gap-2 rounded-md border border-slate-200 p-3">
          <input
            placeholder="Missing field (e.g. product_dose)"
            value={missingField}
            onChange={(e) => setMissingField(e.target.value)}
            className="rounded-md border border-slate-300 px-2 py-1 text-sm"
          />
          <input
            placeholder="Question to ask the reporter"
            value={questionText}
            onChange={(e) => setQuestionText(e.target.value)}
            className="rounded-md border border-slate-300 px-2 py-1 text-sm"
          />
          <button
            onClick={() => {
              if (missingField && questionText) {
                onRequestFollowup(missingField, questionText);
                setMissingField("");
                setQuestionText("");
                setShowFollowupForm(false);
              }
            }}
            disabled={isBusy}
            className="self-start rounded-md bg-brand-baltic px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-baltic-dark disabled:opacity-50"
          >
            Send follow-up request
          </button>
        </div>
      )}

      {showDuplicateForm && (
        <div className="mt-3 flex flex-col gap-2 rounded-md border border-slate-200 p-3">
          <input
            placeholder="Duplicate-of report ID"
            value={duplicateId}
            onChange={(e) => setDuplicateId(e.target.value)}
            className="rounded-md border border-slate-300 px-2 py-1 text-sm"
          />
          <button
            onClick={() => {
              if (duplicateId) {
                onMarkDuplicate(duplicateId);
                setDuplicateId("");
                setShowDuplicateForm(false);
              }
            }}
            disabled={isBusy}
            className="self-start rounded-md bg-brand-baltic px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-baltic-dark disabled:opacity-50"
          >
            Confirm duplicate
          </button>
        </div>
      )}
    </div>
  );
}
