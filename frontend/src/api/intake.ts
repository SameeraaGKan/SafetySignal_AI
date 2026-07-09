import { apiClient } from "./client";
import type { ChatMessage } from "../lib/types";

export interface CreateSessionResponse {
  session_id: string;
  report_id: string;
  requires_consent: boolean;
}

export async function createSession(reporterType: string): Promise<CreateSessionResponse> {
  const { data } = await apiClient.post("/intake/sessions", {
    reporter_type: reporterType,
    channel: "chat",
  });
  return data;
}

export async function giveConsent(
  sessionId: string,
  consentGiven: boolean
): Promise<{ status: string; first_question?: ChatMessage }> {
  const { data } = await apiClient.post(`/intake/sessions/${sessionId}/consent`, {
    consent_given: consentGiven,
  });
  return data;
}

export interface PostMessageResponse {
  user_message: ChatMessage;
  agent_message: ChatMessage;
  session_status: string;
  is_complete: boolean;
  show_emergency_warning: boolean;
}

export async function postMessage(sessionId: string, content: string): Promise<PostMessageResponse> {
  const { data } = await apiClient.post(`/intake/sessions/${sessionId}/messages`, { content });
  return data;
}

export async function getSession(sessionId: string) {
  const { data } = await apiClient.get(`/intake/sessions/${sessionId}`);
  return data;
}

export async function manualIntake(payload: {
  reporter_type: string;
  pasted_note?: string;
}): Promise<{ report_id: string; status: string }> {
  const { data } = await apiClient.post("/intake/manual", payload);
  return data;
}
