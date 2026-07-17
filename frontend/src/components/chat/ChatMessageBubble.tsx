import type { ChatMessage } from "../../lib/types";

export function ChatMessageBubble({ message }: { message: ChatMessage }) {
  if (message.message_type === "disclaimer") {
    return <div className="mx-auto max-w-md text-center text-xs text-slate-500">{message.content}</div>;
  }

  const isUser = message.sender === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[80%] rounded-lg px-4 py-2 text-sm whitespace-pre-wrap ${
          isUser ? "bg-brand-baltic text-white" : "bg-white border border-slate-200 text-slate-800"
        }`}
      >
        {message.content}
      </div>
    </div>
  );
}
