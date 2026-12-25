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

// Logins (v2): one login can be an earner, a caregiver and a parent at once.
export type RoleName = "earner" | "caregiver" | "parent";

export type Role = {
  role: RoleName;
  family_id: string;
  family_name: string;
  parent_id: string | null; // only for the parent role
  parent_name: string | null;
};

export type Me = {
  user_id: string;
  phone: string;
  roles: Role[];
  telegram: boolean; // false: messages stay in the app's chat and Telegram isn't shown
};

export type Member = {
  id: string;
  name: string;
  role: "owner" | "caregiver"; // owner = the earner
  phone: string;
  telegram_connected: boolean;
  has_login: boolean; // false until that phone signs in for the first time
};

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

// web_chat: a reply in the app's chat. web_parent: the button on the parent's screen.
export type ConfirmedVia = "telegram" | "web_chat" | "web_parent" | "web_caregiver" | "web_earner";

export type DoseEvent = {
  id: string;
  medicine_name: string;
  strength: string | null;
  slot: Slot;
  scheduled_at: string;
  status: DoseStatus;
  reminded_at: string | null;
  followed_up_at: string | null;
  resolved_at: string | null;
  confirmed_via: ConfirmedVia | null; // how it was marked taken (null until then)
};

// One day of the adherence chart, in the parent's time zone.
export type AdherenceDay = {
  day: string; // YYYY-MM-DD
  taken: number;
  missed: number; // no reply after the follow-up, or not taken
  not_sent: number; // reminder skipped because it was too late
  pending: number; // still to come, or waiting for a reply
};

// One time the parent asked for help.
export type SosCall = {
  text: string; // their own words, or which button they pressed
  source: "telegram" | "web_button" | "web_chat"; // where they asked
  at: string;
};

export type Alert = {
  id: string;
  parent_id: string;
  kind: "missed_dose" | "sos" | "unknown_reply" | "low_stock";
  status: "open" | "acknowledged";
  details: {
    medicines?: string[];
    local_time?: string;
    text?: string; // sos and unknown_reply: the parent's own words
    source?: SosCall["source"]; // sos only
    again?: SosCall[]; // sos only: they asked again while it was open
    medicine?: string; // low_stock
    days_left?: number | null;
  };
  created_at: string;
  acknowledged_at: string | null;
  resolution: "on_it" | "false_alarm" | null; // SOS only
};

// An open SOS, for the full-screen alarm.
export type Alarm = {
  id: string;
  family_id: string;
  parent_id: string;
  parent_name: string;
  text: string;
  source: SosCall["source"];
  created_at: string;
  again: SosCall[]; // they asked again since then, the latest last
  notify_count: number; // how many times the alert was sent again (only on Telegram)
  contacts: { name: string; role: "parent" | "owner" | "caregiver"; phone: string }[];
  // status: queued, waiting (not opened in the app yet), opened, sent or failed
  deliveries: { member_name: string; status: string; error: string | null }[];
};

// Medicine stock for one medicine (tablets, or whatever unit the dose uses).
export type Stock = {
  medicine_id: string;
  name: string;
  strength: string | null;
  tracked: boolean; // false until a refill or count is recorded
  units_left: number | null;
  units_used: number | null; // since the last refill or count
  units_per_dose: number;
  units_per_dose_assumed: boolean; // the prescription didn't say, so 1 is used
  daily_use: number | null;
  days_left: number | null;
  runs_out_on: string | null;
  last_refill_at: string | null;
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

// One route of the API over the last 24 hours, or all of them together.
export type RouteStats = {
  route: string;
  requests: number;
  errors: number; // answered with 500 or higher
  slow: number; // took a second or longer
  avg_ms: number;
  max_ms: number;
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
  cost_today_usd: number; // since midnight, India time
  daily_budget_usd: number | null; // at this point nothing calls the AI until midnight
  messages_by_status: Record<string, number>;
  inbound_messages: number;
  llm_errors: number;
  failed_sends: number;
  all_requests: RouteStats;
  routes: RouteStats[]; // the 10 that need a look first
  worker: {
    running: boolean;
    last_round_at: string | null;
    took_ms: number | null;
    failed_steps: string[];
  };
};

// The alert a chat message is about, and who has already seen it.
export type ChatAlert = {
  id: string;
  kind: Alert["kind"];
  status: Alert["status"];
  resolution: "on_it" | "false_alarm" | "refilled" | null;
  seen_by: string | null;
  seen_at: string | null;
};

// One line of the chat with the bot (S19).
export type ChatMessage = {
  id: string;
  sender: "bot" | "me";
  at: string;
  kind: string; // bot: reminder, follow_up, alert, consent, ack. me: button or text
  text: string | null; // null for "me": what a person types is never stored
  intent: string | null; // me: what it was understood to mean
  buttons: [label: string, data: string][]; // `data` goes back in POST /chat/tap
  taken: boolean; // reminders: every dose on it is taken
  alert: ChatAlert | null;
};

// The answer to a typed message. "reply": it was a reply to the bot, not a question.
export type ChatKind =
  | "answer" | "not_found" | "refused" | "see_doctor" | "emergency" | "error" | "reply";
export type ChatReply = {
  reply: string | null; // the assistant's answer (S13); null when the bot handled the message
  kind: ChatKind;
  guardrail: string | null; // which guardrail replaced the model's reply, if any
  sos_raised: boolean; // the parent's message had emergency words: the family was alerted
  message_id: string | null; // the line in `messages` that stands for what was typed
  messages: ChatMessage[]; // the conversation with the bot as it now stands
};

// Lab reports (S14). Only values the earner approved reach the charts.
export type LabTest = { key: string; name: string; unit: string }; // unit: the chart unit

export type LabReportStatus =
  | "uploaded" | "extracting" | "needs_review" | "approved" | "rejected" | "failed" | "stored";

// One value as the AI read it, with the review flag the API adds.
export type ExtractedLabResult = {
  test: string; // one of the tracked tests' keys
  name_on_report: string;
  value: number | null; // null: not a plain number on the report (for example "< 8.0")
  unit: string | null;
  ref_low: number | null;
  ref_high: number | null;
  confidence: number;
  needs_review: boolean; // unsure, impossible for the test, or the same test read twice
};

export type LabReport = {
  id: string;
  parent_id: string;
  kind: "lab_report" | "other"; // other: only stored, never read by the AI
  file_name: string;
  mime_type: string;
  status: LabReportStatus;
  created_at: string;
  prompt_version: string | null;
  extracted: {
    is_lab_report: boolean;
    collected_on: string | null; // the sample date, when the report prints one
    results: ExtractedLabResult[];
    other_tests: string[]; // tests on the report that the app doesn't track
    unreadable_parts: string[];
  } | null;
  approved_at: string | null;
};

// Where a value sits against the lab's own printed range: a label, never an alert.
export type RangePosition = "below" | "within" | "above" | "no_range";

export type LabResult = {
  id: string;
  report_id: string;
  test: string;
  name: string;
  value: number;
  unit: string;
  ref_low: number | null;
  ref_high: number | null;
  collected_on: string; // YYYY-MM-DD, the sample date
  position: RangePosition;
  charted: boolean; // false: in another unit, so listed but not charted
};

// --- Medical history (S15). Dates are partial: "2015", "2015-03" or "2015-03-10". ---

export type HistoryKind = "condition" | "allergy" | "surgery" | "past_medicine";

export type HistoryEntry = {
  id: string;
  kind: HistoryKind;
  title: string;
  since: string | null;
  until: string | null;
  details: string | null;
};

export type HealthProfile = {
  blood_group: string | null;
  birth_year: number | null;
  doctor_name: string | null;
  doctor_phone: string | null;
  hospital: string | null;
  care_notes: string | null;
};

export type HistoryMedicine = {
  id: string;
  name: string;
  strength: string | null;
  instructions: string | null;
  active: boolean;
  start_date: string; // when the reminders began
  end_date: string | null;
  taking_since: string | null; // as the family remembers it
  condition_id: string | null;
};

export type MedicalHistory = {
  profile: HealthProfile;
  entries: HistoryEntry[];
  medicines: HistoryMedicine[];
};

// --- Prescription safety check (S17): what the earner should know before approving. ---

export type PrescriptionCheck = {
  allergies: string[]; // every recorded allergy, matched or not
  warnings: { medicine: string; allergy: string; reason: string }[];
  current: {
    id: string;
    name: string;
    strength: string | null;
    status: "same" | "changed" | "missing"; // against the new prescription
    matched: string | null;
    changes: string[]; // "strength: 5 mg → 10 mg"
  }[];
};

// --- Home remedies (S18): a fixed list, checked against the parent's records. ---

export type RemedySource = { name: string; url: string };

export type RemedySuggestion = {
  remedy: {
    key: string; title: string; how: string; why: string; sources: RemedySource[];
  };
  helps: string[]; // the parent's diagnoses it's for
  status: "good" | "weak" | "ask" | "avoid";
  // What in the records speaks against it. No source: the family's own allergy record.
  notes: { because: string; reason: string; source: RemedySource | null }[];
};

export type HomeRemedies = {
  suggestions: RemedySuggestion[];
  see_doctor: { condition: string; when: string; source: RemedySource }[];
  no_remedies_for: string[];
  medicines_without_rules: string[];
  pages_read_on: string;
};
