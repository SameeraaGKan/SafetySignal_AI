export type UserRole = "patient" | "caregiver" | "healthcare_professional" | "reviewer" | "admin";

export interface User {
  user_id: string;
  email: string;
  name: string;
  role: UserRole;
  organization: string | null;
  consent_status: string;
}

export interface ChatMessage {
  message_id: string;
  sender: "user" | "agent" | "system";
  content: string;
  message_type: "text" | "question" | "disclaimer" | "emergency_warning";
  created_at: string;
}

export interface ReportListItem {
  report_id: string;
  reporter_type: string;
  status: string;
  seriousness_flag: string | null;
  triage_categories: string[];
  completeness_score: number | null;
  completeness_band: string | null;
  created_at: string;
}

export interface PatientOut {
  initials: string | null;
  age: number | null;
  age_unit: string | null;
  sex: string | null;
  weight_kg: number | null;
  country: string | null;
  state: string | null;
  identifiable_patient_flag: boolean;
  ai_confidence: number | null;
}

export interface ProductOut {
  product_id: string;
  product_name: string;
  dose: string | null;
  route: string | null;
  frequency: string | null;
  start_date: string | null;
  stop_date: string | null;
  lot_number: string | null;
  indication: string | null;
  suspect_flag: boolean;
  ai_confidence: number | null;
}

export interface EventOut {
  event_id: string;
  event_term: string;
  event_description: string;
  event_start_date: string | null;
  event_end_date: string | null;
  outcome: string | null;
  hospitalized: boolean | null;
  seriousness_criteria: string[];
  ai_confidence: number | null;
}

export interface FollowUpOut {
  followup_id: string;
  missing_field: string;
  question_asked: string;
  response_received: string | null;
  status: string;
  date_requested: string;
  date_completed: string | null;
}

export interface ReportDetail extends ReportListItem {
  source_channel: string;
  original_text: string;
  duplicate_of_report_id: string | null;
  follow_up_required: boolean;
  generated_narrative: string | null;
  show_emergency_warning: boolean;
  reviewer_notes: string | null;
  updated_at: string;
  submitted_at: string | null;
  patient: PatientOut | null;
  products: ProductOut[];
  events: EventOut[];
  followups: FollowUpOut[];
  messages: ChatMessage[];
}
