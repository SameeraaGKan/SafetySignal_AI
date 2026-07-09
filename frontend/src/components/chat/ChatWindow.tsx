import { useEffect, useRef, useState } from "react";

import type { ChatMessage } from "../../lib/types";
import { ChatMessageBubble } from "./ChatMessageBubble";
import { EmergencyWarningBanner } from "./EmergencyWarningBanner";
import { TypingIndicator } from "./TypingIndicator";

interface ChatWindowProps {
  messages: ChatMessage[];
  onSend: (content: string) => void;
  isSending: boolean;
  isComplete: boolean;
  showEmergencyWarning: boolean;
}

export function ChatWindow({ messages, onSend, isSending, isComplete, showEmergencyWarning }: ChatWindowProps) {
  const [draft, setDraft] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending]);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!draft.trim() || isSending || isComplete) return;
    onSend(draft.trim());
    setDraft("");
  }

  return (
    <div className="flex flex-col gap-3">
      {showEmergencyWarning && <EmergencyWarningBanner />}
      <div className="flex flex-col gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4 min-h-[320px] max-h-[55vh] overflow-y-auto">
        {messages.map((m) => (
          <ChatMessageBubble key={m.message_id} message={m} />
        ))}
        {isSending && <TypingIndicator />}
        <div ref={bottomRef} />
      </div>
      <form onSubmit={handleSubmit} className="flex gap-2">
        <input
          className="flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-slate-100"
          placeholder={isComplete ? "This report has been submitted." : "Type your answer..."}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          disabled={isSending || isComplete}
        />
        <button
          type="submit"
          disabled={isSending || isComplete || !draft.trim()}
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          Send
        </button>
      </form>
    </div>
  );
}
