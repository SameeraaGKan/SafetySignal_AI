import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import * as intakeApi from "../../api/intake";
import { ChatWindow } from "../../components/chat/ChatWindow";
import { NonDiagnosticDisclaimer } from "../../components/chat/NonDiagnosticDisclaimer";
import { BackButton } from "../../components/shared/BackButton";
import type { ChatMessage } from "../../lib/types";

export function IntakeChatPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [showEmergencyWarning, setShowEmergencyWarning] = useState(false);

  const sessionQuery = useQuery({
    queryKey: ["intake-session", sessionId],
    queryFn: () => intakeApi.getSession(sessionId!),
    enabled: !!sessionId,
  });

  const sendMutation = useMutation({
    mutationFn: (content: string) => intakeApi.postMessage(sessionId!, content),
    onSuccess: (data) => {
      if (data.show_emergency_warning) setShowEmergencyWarning(true);
      queryClient.setQueryData(["intake-session", sessionId], (prev: any) => {
        if (!prev) return prev;
        return { ...prev, messages: [...prev.messages, data.user_message, data.agent_message] };
      });
      if (data.is_complete) {
        setTimeout(() => navigate(`/intake/${sessionId}/summary`), 800);
      }
    },
  });

  if (sessionQuery.isLoading) {
    return <div className="p-8 text-center text-slate-500">Loading your conversation...</div>;
  }
  if (sessionQuery.isError || !sessionQuery.data) {
    return <div className="p-8 text-center text-red-600">We couldn't load this conversation.</div>;
  }

  const messages: ChatMessage[] = sessionQuery.data.messages;
  const isComplete = sessionQuery.data.status === "completed" || !!sendMutation.data?.is_complete;

  return (
    <div className="mx-auto max-w-2xl rounded-3xl border border-white/60 bg-white/60 p-6 shadow-xl backdrop-blur-xl sm:p-8">
      {!isComplete && <BackButton fallbackTo={`/intake/${sessionId}/consent`} className="mb-4" />}
      <h1 className="text-xl font-bold text-slate-900">Tell us what happened</h1>
      <p className="mt-1 text-sm text-slate-500">Answer at your own pace — one question at a time.</p>
      <div className="mt-4">
        <NonDiagnosticDisclaimer />
      </div>
      <div className="mt-4">
        <ChatWindow
          messages={messages}
          onSend={(content) => sendMutation.mutate(content)}
          isSending={sendMutation.isPending}
          isComplete={isComplete}
          showEmergencyWarning={showEmergencyWarning}
        />
      </div>
    </div>
  );
}
