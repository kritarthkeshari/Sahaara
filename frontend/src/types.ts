// Shapes returned by the API (see backend/app/schemas.py).

export type Slot = "morning" | "afternoon" | "night";
export type Frequency = "daily" | "weekly" | "as_needed";

export type Parent = {
  id: string;
  name: string;
  phone: string;
  language: string;
  consent_status: string;
  morning_time: string;
  afternoon_time: string;
  night_time: string;
};

export type Family = { id: string; name: string; role: string; parents: Parent[] };

export type ExtractedMedicine = {
  name: string;
  strength: string | null;
  form: string | null;
  units_per_dose: number | null;
  frequency: Frequency | null;
  timings: Slot[];
  days_of_week: string[];
  duration_days: number | null;
  instructions: string | null;
  confidence: number;
  needs_review: boolean;
};

export type Prescription = {
  id: string;
  parent_id: string;
  status: "uploaded" | "extracting" | "needs_review" | "approved" | "rejected" | "failed";
  created_at: string;
  extracted: {
    medicines: ExtractedMedicine[];
    multiple_patients: boolean;
    unreadable_parts: string[];
  } | null;
};

export type Medicine = {
  id: string;
  name: string;
  strength: string | null;
  units_per_dose: number | null;
  frequency: Frequency;
  instructions: string | null;
  end_date: string | null;
  schedules: { slot: Slot; time_of_day: string; days_of_week: string[] }[];
};

export type DoseStatus =
  | "scheduled" | "reminded" | "taken" | "not_taken" | "unconfirmed" | "skipped";

export type DoseEvent = {
  id: string;
  medicine_name: string;
  strength: string | null;
  slot: Slot;
  scheduled_at: string;
  status: DoseStatus;
  reminded_at: string | null;
  followed_up_at: string | null;
};

export type Alert = {
  id: string;
  parent_id: string;
  kind: "missed_dose" | "sos" | "unknown_reply";
  status: "open" | "acknowledged";
  details: { medicines?: string[]; local_time?: string; text?: string };
  created_at: string;
};

export type TelegramLink = { url: string; connected: boolean };

export type MessageLogItem = {
  direction: "out" | "in";
  at: string;
  kind: string;
  text: string | null;
  status: string | null;
  error: string | null;
  intent: string | null;
  intent_source: string | null;
};

export type OpsMetrics = {
  llm_calls: number;
  llm_by_purpose: Record<string, number>;
  llm_by_status: Record<string, number>;
  latency_ms_avg: number | null;
  latency_ms_p50: number | null;
  latency_ms_p95: number | null;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  messages_by_status: Record<string, number>;
  inbound_messages: number;
  llm_errors: number;
  failed_sends: number;
};
